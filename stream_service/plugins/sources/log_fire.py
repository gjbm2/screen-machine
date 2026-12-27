"""Log fire: a hearth fire simulated as burning gas over a pile of logs, at real scale and real speed.

Source: Original.  The method follows the published fire literature (no code copied):
        https://graphics.stanford.edu/papers/fire-sg02/ (Nguyen, Fedkiw & Jensen 2002: gas expansion at the flame,
        the T^4 cooling law, vorticity confinement stronger in the hot products, black-body colour with the eye's
        chromatic adaptation), https://www.slideshare.net/slideshow/flameworks-gtc-2014/33407873 (NVIDIA
        FlameWorks: fuel / temperature fields, MacCormack advection of the scalars, heat haze from the temperature
        gradient), https://andrewkchan.dev/posts/fire.html (the solver order),
        https://jcgt.org/published/0002/02/01/ (Wyman, Sloan & Shirley 2013: the analytic CIE matching functions).
Author: smfx
License: MIT
license_class: permissive

What is simulated.  Five vertical slices through the pile (back to front; z = ZL), each its own 2D gas
simulation on a 1.0 x 0.75 m window, all of them in every kernel launch, each trading gas, heat and momentum
with its neighbours (XZ, XV) so the fire burns as one body.  240 steps a second (SUB_HZ).  Per slice:
  * velocity on 256 x 192 cells (3.9 mm): semi-Lagrangian advection, buoyancy from temperature, a slow draught,
    a drifting curl-noise room turbulence, vorticity confinement (more in the hot gas), then a pressure
    projection whose divergence carries the gas expansion of the reaction (the flames' fullness).  Open sides
    and top, a closed floor.
  * four scalars on 512 x 384 cells, MacCormack-advected: fuel gas, air, temperature, soot.  Fuel seeps from the
    upper surfaces of the logs where the slice cuts them (a source map built from the same cylinders the picture
    is drawn from), in patches that wander along the logs over seconds, plus a few short-lived crack jets.  It
    burns only where it meets air (so flames are sheets that pinch off into tongues), heats the gas, and the
    gas cools by T^4 (faster where sooty).  Soot forms in the hot fuel after a short lag (the dark / blue base)
    and burns out in hot air (the crisp tips: a flame ends where its soot is gone, not where the gas is cool).
The slices are not a projection, so the fuel core is drawn lit as if seen through the sheet in front of it.

The wood.  Each log has a surface map (lf_fuel): it dries, gives off gas, chars, glows and thins; it breaks in two
and crumbles into the ember bed, and a new log is laid when the fire runs low.  The logs are rigid bodies
(_lib/logpile.py, a process of its own) resting on each other and on the fireplace.  The fireplace is `style`
(FIREPLACES: hearth, great_hall, victorian, palace, bonfire): its shape, materials, view and how the pile sits.
docs/PC22_LOG_FIRE.md says what is unfinished.

What is drawn.  A static pre-pass (once, at setup) ray-traces the pile: capped cylinders with wavering
outlines, bark that chars towards the middle, alligator-cracked char with ash on top, end grain, an ash and
ember bed, a sooty brick fireback; per pixel it keeps albedo, an ember weight, depth, and how much light the
point takes from three places in the fire and from the ember bed (inverse square, cosine, shadowed by the
logs).  Each frame: emission per slice (soot x black-body at its temperature, through a ramp integrated from
Planck's law with the 1/wavelength emissivity of soot and a von Kries adaptation towards the fire's own
white; blue from the reaction rate where there is no soot yet), sparks (particles riding the simulated flow,
drawn as streaks), a mip chain of the emission (bloom, and the fire's light on the scene: the three light
values are read from it, so the room flickers with the fire), heat haze on what is behind the plume, and a
per-channel film shoulder (hot orange runs to yellow then white, as a camera has it) with a static dither.

Macros: energy -> how hard it burns (fuel, turbulence, spark rate); pulse -> a bellows puff (a little extra
fuel and lift, no jump); speed scales the simulation clock (1 = real time, 0 freezes); intensity is output
gain.  The fire has its own colour: no palette, `warmth` moves the white balance instead.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import zlib

import numpy as np

import smconfig
from stream_service.gpu import raw_module
from stream_service.plugins.base import Source

from stream_service.plugins._lib.cuda import HELPERS, launch_2d
from stream_service.plugins._lib.own_hdr import MAP, PEAK_X, HdrSource
from stream_service.plugins._lib.logpile import make_pile, where_to_lay
from stream_service.plugins._lib.params import num, standard_scene_params
from stream_service.plugins._lib.upsample import internal_size, present
from stream_service.plugins._lib.params import button as _button
from stream_service.plugins._lib.params import enum as _enum

log = logging.getLogger(__name__)

NL = 5                         # slices
VW, VH = 256, 192              # velocity cells per slice
GW, GH = 512, 384              # scalar cells per slice
EW, EH = 1024, 768             # emission texels per slice
DOM_W, DOM_H = 1.0, 0.75       # the slice window, metres
X0 = -0.5 * DOM_W
CELL = DOM_W / VW              # metres per velocity cell
ZL = (-0.14, -0.07, 0.0, 0.07, 0.14)        # slice depths, metres (z towards the viewer)
# The wood's gas was set by eye on three sheets 14 cm apart, two of them out where they cut little wood.  More
# sheets cut more of the pile and warm one another, and the same setting gives a fire half as big again: this
# brings the gas per sheet back so the fire is the size it was (measured: light 1.5x at 1, 1.1x at this).
GAS_NL = (3.0 / NL) ** 0.85
ZW = -0.42                     # the fireback
CAM = (0.0, 0.55, 2.2)
VIEW_H = 0.85                  # metres of height seen at z = 0 (landscape)
FLOOR_AT = 0.12                # metres of view below the floor line at z = 0
MAX_LOGS = 8                   # places for logs: five laid, the rest for new ones and for the halves of broken ones
MAXCO = 256                    # lumps of ember in the bed
MAXJ = 6                       # crack jets
NSPK = 256                     # sparks
LEVELS = 6
FADE_OUT_S, FADE_IN_S = 0.8, 1.8   # a change of fireplace: to black, then up from black
# The wind's gusts out of doors: three Ornstein-Uhlenbeck processes (each a random walk pulled back to 0 over its
# time, so none has a period of its own: the "wafting in waves" of a sum of sines is not in them).  Their times, s,
# and shares of the variance: the lulls and surges over most of a minute, the gusts of several seconds, the quick
# ones; together the wind's speed varies by WIND_GUST of itself (near the ground sigma_u / U ~ 1 / ln(z / z0) ~
# 0.25-0.3).  Gusts quicker than a second are smaller than the box: those are the swirls carried on the wind (TURB1).
WIND_OU = ((20.0, 0.25), (3.0, 0.35), (0.6, 0.40))   # (owner, 22 Dec: "too stably 'wavey' ... wind is too strong":
# The flames' clock against real time.  Gas this size rose and turned over too slowly by the owner's eye ("feels
# like I'm watching the fire in slow motion", 22 Dec) and by the footage (a frame changed a third as much as a
# real fire's); 1.6 he found right ("clock rate is now kinda ok").  Only the gas runs on it: the wood, the wind,
# the cracks and the crackle keep real time.
FLOW_SPEED = 1.6      # (now TUNE["CLOCK"], x the fire's size: _advance)
CLOCK_D, CLOCK_BAND = 0.53, (0.85, 1.15)    # the brick hearth's fire's width, m; and how far a fire's size moves its clock
WIND_VEER = 0.14                                      # the direction's wander, rad / sqrt(s): ~90 degrees in two minutes
WIND_GUST = 0.5                                       # gustier, quicker, and lulls nearly to calm)
CRUMBLE_S = 1.6                # seconds a spent piece takes to sink into the bed
LIVE_SAMPLES = 0.15e6          # pre-pass samples a frame for what is moving (about 1.5 ms on the P4000)
LIVE_FAST = 0.003              # ... but a log this far (m) from where it is shown is drawn whatever that costs
# The whole re-trace's band of rows a frame goes by what it costs, not by a count.  A band's time is a fixed part
# (one pixel's own trace, start to end: the card cannot do it any faster however few the rows) and a part by the
# row; both differ several-fold by fireplace and up one picture.  A frame takes the rows that fit the room it has.
RT_SEG = 40                    # the two costs are kept by bands of this many rows up the picture
RT_MIN_ROWS = 8                # fewer rows than this are not worth a band's fixed part
RT_MARGIN = 0.6                # ms kept clear of what lets the renderer bring a held scene back (0.8 of its limit)
RT_MARGIN_FAST = 0.9           # ... and of the limit itself (while something is falling; for a lone band: below)
RT_MAX_MS = 2.0                # the most a frame gives it, whatever the room
RT_CATCH = True                # what crept during a whole trace is drawn behind the picture before the swap
RT_TILE_MS = 1.2               # where 8 whole rows cost more than the room: so many columns of them as cost this
                               # (ms), the rest of the rows in the next frames; no tile narrower than RT_MIN_COLS
RT_MIN_COLS = 320
LIVE_LONE = True               # a log carried or falling whose boxes cost more than LIVE_MS: drawn every other
                               # frame (the renderer does not count a lone dear render), not every frame
RT_CATCH_SAMPLES = 0.1e6       # ... so many samples in a frame (about 1.5 ms on the P4000), every other frame
LIVE_CREEP = 1.0e-3            # a log under this far (m) from where it is shown, and not drawn live in the last half
                               # second, is not drawn live: the whole trace brings it (0: every 0.25 mm, as before)
LIVE_MS = 2.0                  # what is moving but not carried or falling is drawn so many ms a frame at most (by
                               # what a sample costs on this card): a log's boxes over a few frames, not all in one
HEARTH_GAS = 0.080             # the brick hearth's logs' gas, burning well as laid at its default size (scene_state.flames)
JACOBI = 8                     # (the long wavelengths are lf_coarse's: see "the pressure across the fire"; 20 until 23 Dec)
JK = 4                         # ... taken this many to a launch (lf_jacobik)
assert VW % 16 == 0 and VH % 16 == 0 and JACOBI % JK == 0 and (VW // 8) * (VH // 8) <= 1024
SUB_HZ = 120.0
MAX_SUB = 4
FIT_HZ_GRACE, FIT_HZ_BACK_S = 45.0, 20.0   # (owner, 22 Dec: "we had better flicking performance this morning":
                               # a start-up compile's hold left the physics at 60 steps for minutes)
FIT_FLOOR_HZ = 120.0           # the fewest steps a second the fit comes down to (fewer: only as asked for by hand)
FIT_HEAD_MS = 0.5              # ... leaving this much of what the renderer allows the scene
FIT_START = 0.75               # ... and at the start that share of it at the most: a fire just lit is cheaper to
                               # draw than it will be (the picture measured 2.4 ms in its first second, 4.7 established)
FIT_N = 30                     # a measure is the median of so many renders
FIT_UP_MS, FIT_UP_S = 0.5, 20.0    # a rate up would fit with so much more to spare for so long: more steps
FIT_HZ_MIN = 240.0     # (was 60: no cut at all now, owner 22 Dec 23:20)
_FIT_HZ_MIN_WAS = 60.0              # the fewest physics steps a second a held scene comes down to (60: one a frame;
                               # 120.0: as it was).  Needed twice, 60 is kept: no more tries at 120 (each try
                               # that fails is a spell at every second frame)
STEP_REF_PASSES = 1            # pressure passes a step below STEP_REF_HZ, as a multiple (2: as many a second as at it)
STEP_REF_HZ = 180.0            # below this many steps a second, what the solver does by the step (the smoothing a
                               # trace-back leaves, the clamped diffusion and viscosity, the hourglass filter, the
                               # fuel met along a path, the cooling's step) is done as at this rate.  0: left as it is.
GBUF_THREADS = True            # the pre-pass at four samples a pixel: a thread a sample (lf_gbuf_r).  False: as it was
GBUF_ALL = True                 # ... in every fireplace (patched with parts=...,gbufall), not the brick hearth only
DETAIL = True                   # what is built round the fire at the output's own pixels (the detail layer: _detail_begin)
DETAIL_NS = 2                   # ... traced at so many samples an output pixel
DETAIL_BLOCK_MS = 800.0         # a change of fireplace: made at once if it is taken to cost no more than this, else
DETAIL_MS = 1.5                 # ... in slices, a frame giving it this at the most (and every other frame where room is short)
DETAIL_FADE_S = 1.5             # ... and it fades in over this
LUT_N = 256
# The fire's light on the scene (lf_chain).  The three lights share all the flames' light on the screen, in world
# units (mean over the screen x the m2 of scene the screen shows at the fire).  SCENE_LIGHT_K makes a brick hearth,
# freshly laid, as bright as it was when each light was the glow at its own spot on the screen (21 Dec: its far
# wall and floor within 3% over its first 12 s).  Each other fireplace was set up by eye under the old light, which
# gave a wider view less per m2 of flame: its number here keeps its fresh fire's light on its room as it was
# (measured the same way; 1 = as the brick hearth).
SCENE_LIGHT_K = 34.0
SCENE_LIGHT_STYLE = {"great_hall": 0.47, "victorian": 0.85, "palace": 0.47, "bonfire": 0.60, "stove": 0.85}
LIGHT_EASE_S = 0.025            # the firelight on the scene follows the flames' this fast (s): no one frame pumps the room
EMBER_EASE_S = 1.0             # ... and the embers' light the fuel's glow: embers are slow
# The picture's exposure of what the fire lights (owner, 22 Dec: "the bricks would almost always be visible when a
# real flame was showing").  The firelight on things is LIFTED where it is dim: x L at the faintest, less as it
# brightens (half way to none at SURR_KNEE, in lf_comp's units of light at the default Hearth light).  L is METERED
# off what is built round the fire (lf_meter): the lift that brings its typical brightness (linear, 1 = white) to
# its target, or its brightest to SURR_BRIGHTEST if that is less; 1 .. SURR_LIFT_MAX; followed over SURR_ADAPT_S
# seconds from SURR_LIFT_START at a fire's laying.  The target is SURR_TYPICAL x (the typical as the fire lights it
# / SURR_TYPICAL) ^ (1 - SURR_FOLLOW): at SURR_FOLLOW 1 every fire's surround is brought to the same brightness, at
# 0 none is lifted; between, a small fire's surround is opened up to but stays the dimmer.  The Hearth light slider
# still scales the whole.
# The governor's settings (_fuel_tick; owner, 22 Dec, live on the hearth: "fire still dying down a bit over time"):
# hold the fire at 0.95 of its size in its first ten minutes (it held 0.7, so a fire was meant to sag by a third),
# act on 8 % off rather than 15 %, rise in 90 s of fuel and fall in 240 s (were 240 and 480), on a minute's average
# (was 150 s), and no letting go on one tick's flare.  long_burn, hearth 1.5 h: flame % lowest 20-min window 0.86
# of its median (was 0.65), max/min 1.41 (was 1.86).
GOV_KEEP, GOV_BAND, GOV_UP_S, GOV_DOWN_S, GOV_AVG_S = 0.95, 0.08, 90.0, 240.0, 60.0
# ... the Victorian grate held at 0.9 of its start and pushed at most 2x (owner: "the Victorian fire is sensibly sized?
# that's important"): at the hearth's 0.95 and 2.5 it grew to 1.7x its start's flame by 35 min, filling the grate.
GOV_KEEP_AT, GOV_MAX_AT = {"victorian": 0.9, "stove": 0.9, "hanging": 0.9}, {"victorian": 2.0, "stove": 2.0, "hanging": 1.6}
# Since the evening of 23 Dec (owner, devtest-r: "dipping down rather a lot") the governor goes by the wood's gas, what
# the flames are made of, from the moment the fire is lit.  By height it learnt a level over ten minutes in which
# nothing held the fire, so how the logs happened to land decided it (of twelve lays of the hearth, all alike in their
# first minute, by the fifth the flames covered 0.2 to 3 % of the picture); and one thin tongue stands as high as a
# full fire's flames: a Victorian grate was being turned down while its flames shrank from 2 % of the picture to 0.1.
# GOV_GAS: the gas of a good lay burning well at the default size (HEARTH_GAS = 1).  The height is still watched from
# above: over GOV_TALL x its own level, it is not pushed, and is turned down unless it is short of gas.
GOV_GAS = {"hearth": 0.95, "victorian": 0.66, "stove": 0.70, "palace": 1.15, "great_hall": 2.0, "bonfire": 1.45, "hanging": 0.80}
GOV_GAS_UP_S, GOV_GAS_DOWN_S, GOV_TALL, GOV_LOW = {"great_hall": 12.0}, 150.0, 1.4, 0.85      # (up: 40 s but for those)
GOV_SAG = 0.7       # under this share of its gas a fire is raked together and lit from its bed (else a new log lies cold on it)
# The gas drawn into the flames, against what the wood gives.  The flames' share of the picture goes as about the 2.7th power
# of the gas (1151 readings of the Victorian, 23 Dec), so the push drawn into them too made a flare of every log that
# caught and a collapse of every dip.  The push now sets how fast the wood burns; the draw is by how the gas stands to
# its hold, to this power, between these.
DRAW_POW, DRAW_MIN, DRAW_MAX, DRAW_S = {"victorian": 2.3, "great_hall": 2.3}, 0.7, {"victorian": 3.6, "great_hall": 3.6}, 25.0      # (1.5 and 2.6 but for those)
TALL = 2.9             # thicknesses: a pile on bars higher than this takes no log (2.2 till they lay criss-cross, which stands higher)
COLD_LOG_S = 330.0      # s of fuel: how long an unlit new log keeps the next one off a fire that is short of gas
GOV_ADD, GOV_WOOD = 0.88, 0.33      # under this share of its gas, or of a full lay's wood, a fire wants a log (before its flames have gone down)
GOV_REF_AT = {}     # m over the logs: a fireplace whose fire is held at a level of its own (else GOV_KEEP of its opening)
ADD_WOOD_AT = {}    # the share of a full lay's wood under which a log goes on whatever the flames (a fireplace kept by its stock)
DYING_AT = 0.25     # the logs' gas against the fire as laid: under this it is raked together and lit from its bed
LAY_VARY = 1.0                 # how unlike two lays of the same fireplace are (0: as authored, to a few mm)
GOV_FLOOR = {"hearth": 0.13, "victorian": 0.10, "palace": 0.11, "great_hall": 0.20, "bonfire": 0.22, "stove": 0.10,
             "hanging": 0.13}   # m
SURR_TYPICAL = 0.009   
SURR_FOLLOW = 0.42   
SURR_BRIGHTEST = 0.14
SURR_KNEE = 1.6                  # (0.30 until 23 Dec: it brought the far wall up to the near one: "great hall walls are ... lit too evenly")
SURR_LIFT_MAX = 6.0   
SURR_LIFT_START = 1.3   
SURR_ADAPT_S = 20.0   
SURR_LIGHT_REF = 1.1 * 0.6       # (P_LIGHT at the default Hearth light: the knee and the meter are in its units)
# The flames' light on what is round them comes from LIGHT_NCH places in the flames (fire_sources: three low among
# the logs, three over the pile, one at the top), each a soft ball of flame: it casts a soft shadow of its own
# (SHADOW_SRC: its radius, x the places' spacing across, so neighbours' penumbrae just meet and seven shadows read
# as one that moves), and it is as bright, a frame at a time, as the flames near it on the screen are (lf_chain).
# All of the flames' light is shared among them, so the fire's whole light is what it was.  (Owner, 22 Dec: "it
# shouldn't be a constant fluctuating glow, but a moving one".)
LIGHT_NCH = 7
SHADOW_SRC, SHADOW_SRC_MIN, SHADOW_SRC_MAX = 0.5, 0.04, 0.10
LIGHT_SRC = 1.6                  # a place's radius as a giver of light, x that: 1 / (r2 + its square), no flat top near it
SHADOW_FRONT = 0.0               # the low places' depth: so far from the pile's middle towards its front (x its half depth)
SHADOW_SHARE = 0.5               # how sharply the flames' light is told apart between places (x their spacing: lf_chain's s)
SHADOW_SWING = 6.0               # how far a place's share swings from its own usual share: 1 = as the flames do; 2: twice
#                                  as far (the flames' own swings, 0.1 to 0.8 s long, made plain; the whole light is the same)
#                                  (2 until 23 Dec: the great hall's light was an even pulse, its pixels' level swinging 15%
#                                  together and only 9% about the room; at 6 the light moving about is 12%, the pulse the
#                                  same; Victorian 11% to 12%.  Owner, 23 Dec: "shadow behaviour ... is an essential part")
SHADOW_SWING_S = 4.0             # ... the usual share: over so many seconds
# LIVE SHADOWS (owner, 23 Dec: "shadows still aren't good enough ... they don't look real yet"; 22 Dec, by a real
# fire: "the shadows duck and dive in a random wave, but ALSO they 'shimmer' in place").  The flames' own light casts
# no baked shadow: every frame its shadows are worked out from where the flames' light is NOW (lf_chain's windows,
# lf_lvs, lf_lv0, lf_lv1), a cell for SHADOW_LIVE_PX pixels of the picture each way, and lf_comp multiplies by them.
SHADOW_LIVE = 1.0                # 1 = on; 0 = off (the pre-pass bakes the seven places' shadows, as before this)
SHADOW_LIVE_PX = 4               # a cell of the live shadows: so many of the picture's pixels each way (the kernels' LSC)
SHADOW_LIVE_GRID = (4, 3)        # the windows over the fire, across by up: each a source (not over the kernels' LSK = 16)
SHADOW_LIVE_BOX = 2.1            # the windows' box at its widest: so many times as wide as the fire's three low places are spread
SHADOW_LIVE_FIT = 2.0            # ... and it follows the flames: half across = so many spreads of their light (0: always the widest)
SHADOW_LIVE_FIT_S = 1.5          # ... over so many seconds
SHADOW_LIVE_REDO = 12            # the cells' lists of what can shadow them are made again every so many frames (the box moves)
SHADOW_LIVE_FIT_MIN = 0.25       # ... never smaller than this of the widest
SHADOW_LIVE_R = 0.7              # a source's radius as a caster of shadows: this x how spread its window's light is ...
SHADOW_LIVE_RMIN, SHADOW_LIVE_RMAX = 0.012, 0.09     # ... within these (m)
SHADOW_LIVE_DZ = 0.035           # the sources stand at different depths of the fire: so far before and behind its middle (m)
SHADOW_LIVE_EASE = 1.0           # the sources follow the flames as fast as the places' light does (x LIGHT_EASE_S)
SHADOW_LIVE_TURNS = 3            # the shadows are worked out in turns: a third of the cells a frame (each cell 20 times a second); 1: all, every frame
SHADOW_LIVE_MIN = 0.05           # a source with less than this share of a cell's light takes the others' shadow (it is not traced)
# The scans, in the order the kernels know them (scan_of): the hearth's wall, its floor, brick, firebrick, dressed
# stone, flagstones, plaster, burnt ground: each its colour x this (a scan is of a wall by daylight, never in a fire),
# and how far round it starts (so the pattern's best part is where it is looked at).
SCAN_USE = (("hearth", (1.40, 1.36, 1.33), 0.12, 1.0), ("floor", (1.35, 1.50, 1.90), 0.3, 1.0), ("brick", (0.95, 0.80, 0.72), 0.45, 1.0),
            ("firebrick", (1.15, 1.12, 1.05), 0.2, 0.72), ("ashlar", (0.76, 0.745, 0.73), 0.30, 0.42), ("flags", (0.95, 1.0, 1.05), 0.4, 1.0),
            ("plaster", (0.80, 0.82, 0.80), 0.0, 1.0), ("burnt", (0.62, 0.62, 0.60), 0.25, 1.0), ("stone", (0.62, 0.60, 0.56), 0.1, 0.42),
            ("travertine", (0.95, 0.90, 0.82), 0.3, 1.0), ("walnut", (0.62, 0.55, 0.50), 0.0, 1.0))
GI_FIRST, GI_MORE, GI_RAYS, GI_ROWS = 32, 8, 256, 24     # the bounce light's rays a cell: at once, a turn, in all; rows of cells a frame
SHADOW_LIVE_SKIP = 0.01          # a cell whose light is all but this the room's return has no shadow worked out
SHADOW_UNDER_GLOW = 10.0         # the bed's light under a grate's bottom bars, x this (its underside, fed by the air)
SHADOW_EMBER_R = 0.02            # the embers' light as a caster of shadows (a fret's slots): a ball this big (m; it was 0.035)
SHADOW_LIVE_GAIN = 1.0           # the live shadows' contrast (1 = as worked out)
SHADOW_UNDER = 0.35              # of the flames' light that comes down through a grate's bottom bars: the bed lies on them
# (the level of the seven places' light on what is built round the fire, against the three places' that the rooms
# were tuned by: the typical brightness as lf_meter has it, same flames, measured)
SHADOW_LEVEL = {"hearth": 1.115, "victorian": 1.152, "palace": 1.081, "great_hall": 1.130, "bonfire": 1.548,
                "stove": 1.152, "hanging": 1.115}
# The brick hearth is looked at as a camera exposed for its flames sees it (owner, 22 Dec, of the brick hearth: "too
# much ambient lighting; too flat"; his reference, a filmed hearth fire: the bricks lit from below by the flames,
# falling off fast, the edges of the box near black).  Its lift is even (no knee: dim light is not brought up more
# than bright, which flattened the fall-off), and the firelight on things has a toe: light far under HEARTH_TOE (in
# lf_comp's units, lifted) falls off as its square, light well over it is as it was.  0: none (the other places).
HEARTH_TOE = 0.10
EMBER_LEVEL_MAX = 3.0          # the embers' light for the most glow (1.1 was the cap, and a laid fire was already past it)
LUT_MAX = 1.25                 # the ramp's top, in temperature units (0 = room, 1 = the hottest soot, ~1700 K)

# physics (velocity cells and seconds unless said)
VMAX = 6.0 / CELL
T_INJ = 0.35                   # the pyrolysis gas leaves the wood warm
T_IGN = 0.15
S_ST = 1.0                     # air per fuel
HEAT = 1.65                    # temperature per unit fuel burnt
KR = 160.0                     # reaction rate, / s (mixing-limited)
T_SHEET = 0.86                 # the sheet in front of a fuel core
# the gas's constants (per second, or per unit; _advance sends them to the kernels each frame)
TUNE = {"CLOCK": 2.0,     # the gas's clock against real time on the brick hearth (1.6 until 22 Dec evening; owner, beside
                           # a real fire: "the speed of the flicker is very rapid, even for smaller flames")
        "BUOY": 20.0,      # lift of gas at temperature 1, m / s^2 (gas at 1500 K in room air: ~4 g; a slice
                           # entrains less than a round plume would, so about half that: the gas peaks near 3.5 m/s,
                           # as a fire this size does)
        "EPS0": 2.5, "EPS1": 1.0, "VISC": 16.0, "MACK": 0.6, "KAPPA": 0.45, "FUEL": 125.0, "VOL": 13.0,
        "SOOTF": 26.0, "SOOTO": 80.0, "C4": 4.5, "CS": 1.2, "C1": 0.9, "O3": 3.5, "VDAMP": 0.6, "VCOLD": 2.5,
        "SPONGE": 8.0,      # the open faces soak up sloshing; the air round the fire is left free to be drawn in
        "RK2": 1.0,         # gas is traced back through the mid-point of its path (a straight trace smears swirls)
        "PATH": 1.0,        # fuel is met along the gas's path this step, not only where it lands
        # x the real diffusivity of hot gas (2e-5 m2/s at room temperature, ~T^1.5).  2 (22 Dec): a puffed tongue's
        # neck burns through and its top goes as a piece, not drawn out into a thread first
        "DIFF": 1.0,        # x the real diffusivity of hot gas (owner, 22 Dec: "we had better flicking performance this morning": 1.4 and 2.0 smoothed it away)
        "TURB1": 0.5,       # the slow drifting swirls put in from outside
        # (1.9 and 26 at first; 2.5 and 29 for an hour on 21 Dec; then the owner, 22 Dec: "I can only make the flames
        # look remotely believbable if I drop 'flicker' down close to 1 (with speed quite high) otherwise the
        # 'scrambled' effect dominates": his sliders stood at 1.03 and 35.5; then, 00:35: "I think flicker
        # should be 1.4 rather than 1.0. We just need to keep an eye on it looking too 'fragmented'")
        # (owner, 22 Dec, at 4K60 and 240 steps a second: "flicker needs to be slightly higher": 1.95; then "flames
        # still look scrambled to me".  The eddies now turn over at their own sizes' rates and are taller than wide,
        # and the tops' jumping comes from puffing (PULSE): 0.7 here jumps as much as 1.95 did, with fewer hooks and
        # torn strands than 1.0 made)
        "TURB2": 1.4,       # (this morning's; 0.7 and 1.15 were too calm, owner 22 Dec) the eddies a flat slice can't make itself (share of the gas's own speed)
        "TURB2_HZ": 35.0,   # ... and how fast they turn over (/ 5: the largest's rate, Hz)
        "TURB2_TOP": 0.8,   # ... and how much stronger they are by three times that distance (the tips flick)
        "TURB2_D": 0.08,    # ... and how far above the wood they reach full strength, m (0: everywhere)
        # Puffing (lf_vel): the lift comes in a wave that climbs the flames from the wood, so tongues neck and let
        # their tops go.  Its share of the lift, either way (under 1: at 1.2 the lift turned over in the troughs, hot
        # gas was pushed down onto the gas rising under it, and tongues ended in flat caps) ...
        "PULSE": 0.0,       # (owner, 22 Dec: "too wavey": a slow swell of the whole flame; off)
        "PULSE_HZ": 4.0,    # ... how often, on the brick hearth (a fire whose flames are longer: more slowly, as 1/sqrt)
        "PULSE_U": 0.9,     # ... and how fast it climbs, m/s, on the brick hearth (longer flames: faster, as sqrt)
        # Physics steps a second (snapped to a whole number per 60 fps frame).  240: at 120 a fast tip crosses the
        # smallest eddies in under a step, and what the step cannot follow shows as scallops (ladder 6.5 at 120,
        # 5.3 at 180, 4.5 at 240, measured 21 Dec with the smear cut to a quarter).
        "SUB_HZ": 240.0,   # (240 until 23 Dec: 14 ms a frame on the P4000, which the renderer shows at 30 fps)
        # The smear along the gas's motion, x half a frame (1/120 s at 60 fps).  It was 1.0, "the eye's
        # persistence": wrong at 60 fps, where the eye does its own on what the screen shows, and the tips (3-5 m/s)
        # came out 3-4 cm long and soft (owner, 21 Dec: "it feels a bit...motion blurred").  A little is kept so a
        # fast tip is a short streak and not two separate images.
        "SHUTTER": 0.25,
        "GAIN": 5.5,        # the soot's brightness
        "HOLLOW": 0.75,     # how much of its glow the unburnt gas inside a flame lacks (0.92 at first: "a bit too translucent")
        "HSOFT": 0.5,       # ... and over how wide a band it loses it (0: a thin bright edge round a dark inside, "an outline")
        "VENT": 0.8,        # how far the wood's gas comes from spots, not evenly along it (0..1)
        "VENT_M": 0.026,    # how big the spots are, m
        "XZ": 0.5,          # of the air a sheet takes from the third dimension, the share that is its neighbour
                            # sheets' gas (heat, fuel, soot and all) and not room air; an outer sheet's far side is room
        "XV": 2.0,          # how fast a sheet's slow movement is drawn to its neighbours' (per second)
        # How deep, front to back, the brick hearth's fire is where its fuel burns, metres (measured: lf_depth).  Room
        # air reaches a fire's gas from the third dimension through the fire's front and back, so it comes that
        # much more slowly to a deeper fire and faster to a thinner one (see lf_depth).  At this depth it comes at
        # the rate the owner set on the hearth (air_mixing): every other fire follows from it.  0: every fire alike.
        "XDEPTH": 0.28,
        "FINGERS": 3.0,     # how much faster room air comes in along its fingers than between them (0: evenly)
        "FINGER_M": 0.04,  # how far apart the fingers are, m
        "FINGER_UP": 0.9,   # how fast they are carried up, m/s
        "WDRAG": 10.0,      # drag on gas at the wood's surface, / s ...
        "WDRAG_M": 0.025,   # ... falling off over this distance, m
        "HOURGLASS": 0.5}   # how much of the cell-to-cell pattern is taken out of the velocity each step
TUNE.update({               # the colour
    "T_HOT": 1.0,           # the soot's temperature where the gas is fresh off the wood (1 = 1700 K)
    "T_TIP": 0.56,          # ... and where its fuel is all but gone (1080 K: deep red, as a flame's tip and edges)
    "Y_F": 0.6,             # the fuel share that counts as fresh
    "Y_SHAPE": 2.2,         # how the temperature falls between them (above 1: the gold keeps to the freshest gas)
    "SHEET": 0.14,          # the brightness of the burning sheet seen edge on, against the glow of the gas
                            # (it was 0.35: a hard bright rim round an even fill, "like cut paper")
    "CONTRAST": 1.7,        # how much steeper than in proportion the glow rises with the soot looked through
    "RIM": 0.07,            # the soot over which a flame's outline goes from nothing to full (smaller: sharper)
    "SOOT_K": 0.9,          # how quickly soot becomes opaque (a flame is partly seen through)
    "DEPTH": 0.85,          # how far a flame's brightness follows its depth (the soot round about), not its own soot
    "STREAK": 0.4,          # how strongly the gas's turning thins and gathers the glow
    "EDGE_K": 25.0,         # how steeply soot cooler than a tip goes dark (per unit of temperature)
    # The blue of a flame is not the soot's glow (soot is never hot enough to look blue): it is the light of the
    # burning itself, seen only where no soot is in front of it: a flame's foot against the wood, a thin jet, the
    # small flames over embers (owner, 21 Dec: "why is there no blue flames at all").
    "BLUE": 0.05,
    "BLUE_V": 1.3,          # the gas speed at which the blue begins, m/s (full at twice that)
    "SPARK_RATE": 60.0,     # sparks the fire throws by itself (per try on burning wood, per (m/s)^2, per second)
    "INSET": 0.07,          # the display transform's inset: the share each channel takes of the other two before
                            # its roll-off (0: channels clip one by one, to pure yellow; AgX's is about 0.07; more
                            # pales bright parts sooner).  Where tongues overlap their light adds and runs to white
    "SHOULDER_P": 1.3,      # the roll-off's tail: 1 = film's long one (gradients far past white), 3 = nearly a clip
    # The glow's brightness against its temperature: the physical ramp to this power.  Physically soot at 1100 K
    # gives a six-hundredth of the light it gives at 1700 K, but against a dark room both are far past "bright" to
    # the eye, which sees a tip as solid light of a redder colour (owner, 21 Dec: "looks like they're
    # semi-transparent ... they're SO much brighter than the darkness").  So the ramp is nearly flat: the
    # temperature gives the hue, the amount of soot the brightness.
    "LUT_GAMMA": 0.30})
TUNE["GAIN"] = 2.6
# The constants the owner tunes by eye, live (21 Dec: "expose controls ... play with params and see effect in real
# time"): each is a setting of the scene, shown in the Room page's Scene settings.  setting -> (constant, lo, hi, label)
KNOBS = {"flicker": ("TURB2", 0.0, 4.0, "Flicker"),
         "translucency": ("HOLLOW", 0.0, 1.0, "Flame translucency"),
         "edge_softness": ("HSOFT", 0.0, 1.0, "Flame edge softness"),
         "flicker_speed": ("TURB2_HZ", 4.0, 40.0, "Flicker speed"),
         "flame_speed": ("CLOCK", 1.0, 3.5, "Flame speed"),
         "smooth_foot": ("TURB2_D", 0.0, 0.3, "Smooth foot (m)"),
         "tip_flicker": ("TURB2_TOP", 0.0, 3.0, "Tip flicker"),
         "lift": ("BUOY", 8.0, 36.0, "Lift"),
         "still_air": ("VCOLD", 0.0, 8.0, "Room-air drag"),
         "swirl": ("TURB1", 0.0, 2.0, "Slow swirl"),
         "thread_burn": ("DIFF", 0.0, 4.0, "Thin-flame burn-out"),
         "wood_gas": ("FUEL", 30.0, 200.0, "Wood gas"),
         "gas_push": ("VOL", 0.0, 30.0, "Gas push"),
         "air_mixing": ("O3", 0.0, 8.0, "Air mixing"),
         "flame_cooling": ("C4", 1.0, 10.0, "Flame cooling"),
         "soot_cooling": ("CS", 0.0, 4.0, "Soot cooling"),
         "flame_gain": ("GAIN", 0.3, 6.0, "Flame brightness"),
         "vents": ("VENT", 0.0, 1.0, "Gas from spots"),
         "vent_size": ("VENT_M", 0.008, 0.08, "Spot size (m)"),
         "fingers": ("FINGERS", 0.0, 30.0, "Air fingers"),
         "finger_gap": ("FINGER_M", 0.015, 0.15, "Tongue spacing (m)"),
         "sheltered": ("WDRAG", 0.0, 40.0, "Drag near the wood"),
         "persistence": ("SHUTTER", 0.0, 3.0, "Eye persistence"),
         "physics_hz": ("SUB_HZ", 60.0, 480.0, "Physics steps a second")}
KNOBS.update({"core_temp": ("T_HOT", 0.7, 1.25, "Core temperature"),
              "tip_temp": ("T_TIP", 0.4, 0.9, "Tip temperature"),
              "fresh_share": ("Y_F", 0.1, 1.0, "Gold reach"),
              "gold_keep": ("Y_SHAPE", 0.5, 5.0, "Gold only when fresh"),
              "soot_opacity": ("SOOT_K", 0.3, 8.0, "Soot opacity"),
              "blue": ("BLUE", 0.0, 0.3, "Blue at jet roots"),
              "blue_speed": ("BLUE_V", 0.3, 4.0, "Blue needs gas speed"),
              "sheet_glow": ("SHEET", 0.0, 3.0, "Burning edges"),
              "heart_contrast": ("CONTRAST", 0.5, 3.5, "Heart-to-rim contrast"),
              "rim": ("RIM", 0.01, 0.4, "Outline softness"),
              "depth_shading": ("DEPTH", 0.0, 1.0, "Depth shading"),
              "streaks": ("STREAK", 0.0, 1.0, "Streaks"),
              "edge_falloff": ("EDGE_K", 0.0, 60.0, "Stray-soot cut"),
              "path_to_white": ("INSET", 0.0, 0.2, "Bright pales to white"),
              "highlight_tail": ("SHOULDER_P", 1.0, 3.0, "Highlight roll-off"),
              "glow_contrast": ("LUT_GAMMA", 0.1, 1.0, "Glow contrast")})
# ---- smoke (owner, 21 Dec: "I also don't see any smoke at all").  Two kinds, as two channels of one field per
# slice: DARK = soot that left the flame unburnt (it absorbs), PALE = tar droplets and steam (they scatter).
# After EmberGen ("extinction smoke temp: temperature under which flames are converted to smoke"), Houdini Pyro
# (smoke from cooled flame, with dissipation) and Pirk et al. 2017 (smoke from the wood's mass loss and moisture).
TUNE.update({
    "SMOKE": 0.25,          # how smoky the fire is, 0..1 (0.25: dry wood burning well - wisps; 1: a smoky fire)
    "SMOKE_T": 0.35,        # the extinction temperature: soot carried below it stops glowing and is smoke
    "SMOKE_THIN": 0.55,     # how fast smoke thins as it spreads out of the slice, / s (steam 1.6 x that)
    "SMOKE_COOLX": 2.5,     # ... and x (1 + this) out of the warm column.  Indoors that is the chimney throat taking
                            # what leaves the plume; out of doors nothing takes it but the frame's edge (a fireplace's
                            # "air" sets it: "thin_cool")
    "SMOKE_LIT": 1.0,       # how strongly it catches the firelight
    "SMOKE_SOOT": 14.0,     # dark smoke per unit of soot that goes out (at SMOKE 0.25)
    "SMOKE_FUEL": 1.8,      # pale smoke per unit of wood gas that cooled unburnt, / s (1.2 until 22 Dec: "more smoke in
                            # general (just that you don't tend to see it much in a fireplace because it draws up
                            # into the chimney)")
    "SMOKE_SURF": 1.5,      # pale smoke off wood that is heating but not alight, / s (the fuel model's to drive)
    "SMOKE_SPREAD": 0.2,    # how much cooled smoke blurs each step (0: wisps stay sharp, 1: ~3e-4 m2/s; it was 0.6:
                            # "a bit blurry rather than really ... smoky")
    "SMOKE_FLUE": 0.3,      # the flue's draw on the air over the hearth, m/s upward (it carries cooled smoke off)
    # Under an open sky there is no flue: the column of warm air over the fire does the drawing.  The share of the
    # heat the sheets give to room air that is kept as the plume's warmth (see lf_smoke): 0 indoors, where the flue
    # takes the column; a fireplace's "air" sets it ("plume").
    "PLUME": 0.0,
    "PLUME_THIN": 0.6,      # how fast that warmth thins as the column widens front to back, / s
    "SMOKE_TAU": 3.0,       # optical depth of unit smoke
    "SMOKE_AMB": 0.035})    # the room's cool light on it
KNOBS.update({
    "smoke": ("SMOKE", 0.0, 1.0, "Smoke"),
    "smoke_temp": ("SMOKE_T", 0.2, 0.7, "Smoke: flame goes out below"),
    "smoke_thin": ("SMOKE_THIN", 0.05, 3.0, "Smoke thins"),
    "smoke_lit": ("SMOKE_LIT", 0.0, 3.0, "Smoke catches firelight")})
# The fuel (see "the fuel" in the kernels).  Its rates run on the fuel's own clock, which burn_speed scales.
TUNE.update({
    "F_K0": 1.3,        # how fast bare hot wood is eaten, mm of radius a minute (under its usual char: about 0.6)
    "F_KC": 0.24,       # ... and glowing char with air on it, mm a minute
    "F_CR": 56.0,       # the char's insulation: exp(-CR x its thickness in m) ... (75 when the char stood 0.6 deep)
    "F_CMIN": 0.1,      # ... never below this
    "F_KAPPA": 0.8,     # char left per wood gone, in depth (wood chars to about four fifths of its size across
                        # the grain: a log keeps most of its girth while it loses most of its weight)
    "F_BDRY": 0.06,     # how fast a dry surface takes up the heat of the gas on it, / s (a tenth of it when wet)
    "F_KW": 0.15,       # drying, / s per unit of heat
    "F_HOX": 0.16,      # heat from the char burning
    "F_KE": 0.30,       # heat an open surface radiates away
    "F_KX": 0.5,        # heat traded with a surface facing it
    "F_KR": 0.10,       # heat from the flames' glow
    "F_BEDR": 1.0,      # how far up the ember bed's glow heats a log's underside: x the bed's own half width (0: touching only)
    "F_BEDGAS": 0.3,    # the bed's own gas, against a log's glowing char's: embers glow and heat, their flame is small
    "F_COND": 0.02,     # heat creeping along the surface
    "F_UNDER": 0.3,     # how much of its gas an underside lets out where it lies on the floor or on a log (with air under it: all)
    "F_GAS": 0.5,       # gas in the slices per unit of wood going (sets the flames' size for a pile burning well)
    "F_COG": 0.25,      # gas off glowing char, the logs' and the bed's (it burns blue, with no soot)
    "F_SHED": 2.0e-4,   # char flaking off as it burns: at this, a third as much again as burns in place goes to the bed
    "F_KCB": 2.5e-4,    # the bed's char burning, / s
    "F_MOIST": 0.20,    # a new log's moisture (kiln-dried; at 0.35 a small basket's new logs lay on it unlit for ten minutes and smothered it)
    "F_BREAK": 0.8,     # a log breaks in two where it has necked to this share of its thickness (and under 2.4 cm)
    "F_KBETA": 2.0,     # how fast a fire's own radiation builds with its breadth, / m: its wood burns as 1 - exp(-F_KBETA x breadth)
    "F_DREF": 0.534,    # ... against the brick hearth's as laid, which is this broad (m): the anchor
    "F_ADD_AT": 0.65,   # (0.55 until 22 Dec: the gate's sags came before the log went on) a new log goes on when the flames have died back to this share of a full fire's (0 = never)
})
KNOBS.update({"wood_rate": ("F_K0", 0.3, 4.0, "Wood burn rate (mm/min)"),
              "char_insulation": ("F_CR", 10.0, 200.0, "Char insulation"),
              "ember_heat": ("F_HOX", 0.02, 0.25, "Ember heat"),
              "wood_moisture": ("F_MOIST", 0.0, 1.0, "New log's moisture"),
              "new_log_at": ("F_ADD_AT", 0.0, 0.8, "New log when flames fall to")})
_P_GAS = (
    "H", "DT", "TIME", "BUOY") + tuple(f"GUST{l}" for l in range(NL)) + ("XZ", "XV", "TURB", "TURBK", "VDAMP", "SOLID", "EPS0", "EPS1",
    "KAPPA", "FUEL", "THR", "KB", "SOOTF", "SOOTO", "C4", "CS", "C1", "O3", "NJ", "GAIN", "BLUE", "EXPO",
    "BLOOM", "HAZE", "LIGHT", "EMBG", "EMBT", "EMBL", "AMB") + tuple(
    f"{b}{l}" for b in ("AX", "BX", "AY", "BY") for l in range(NL)) + ("CU0", "CV0", "CU1", "CV1", "CU2", "CV2", "SPKG", "SEED", "PUFF",
    "FRAME", "EDGE", "GAINOUT", "VCOLD", "VOL", "VISC", "MACK", "SPONGE", "RK2", "PATH", "DIFF", "TURB2",
    "TURB2R", "SHUT", "HOURG", "TURB2D", "XDEPTH", "XDZ", "XDK", "PLUME", "PLUMEK", "PULA", "PULPH", "PULK")
_P_FUEL = ("FDT", "FRT", "FK0", "FKC", "FCR", "FCMIN", "FKAP", "FBDRY", "FKW", "FHOX", "FKE", "FKX", "FKR",
           "FCOND", "FVIG", "FEMB", "FDROPJ", "FCOG", "FSHED", "FKCB", "FUNDER", "FBEDR", "FBEDG", "FGRATE")        # the fuel model's
_P_SMOKE = ("SMKSOOT", "SMKFUEL", "SMKSURF", "SMKT", "SMKTHIN", "SMKSPREAD", "SMKLIT", "SMKTAU", "SMKAMB", "SMKVH", "SMKFLUE", "HSM",
            "SMKCOOLX", "SMKSIDER", "SMKLR", "WIND", "WINDX")   # the smoke's
_P_LOOK = ("THOT", "TTIP", "YF", "YSHAPE", "SOOTK", "SHP", "INSET", "EDGEK", "SPKR", "DEPTH", "STREAK", "BLUEV", "WDRAG", "WDRAGR", "FING", "FINGX", "FINGU", "SHEET", "VENT", "VENTX", "CONTR", "RIM", "TURB2T", "EMBX", "LNORM", "LEASE", "NREF", "HTOE", "HOLLOW", "HSOFT")        # the colour's
P_IDX = {n: i for i, n in enumerate(_P_GAS + _P_FUEL + _P_SMOKE + _P_LOOK)}
# how the settings are grouped on the tuning page (static/scene-settings.html); the rest fall under "Scene"
# The page shows two short groups: what you could change about a real fire in a real room, and how it is looked at.
# Everything else is the model's calibration (constants that stand in for physics the three slices do not resolve);
# a group named "Calibration/..." is folded shut on the page.  A knob named nowhere lands in "Calibration/Other".
GROUPS = {"Fire": ("style", "fire_size", "draught", "smoke", "crackle", "embers", "burn_speed", "new_log_at", "add_log"),
          "Picture": ("zoom", "vshift", "exposure", "warmth", "bloom", "haze", "surround", "translucency", "edge_softness"),
          "Calibration/Flame motion": ("flame_speed", "flicker", "flicker_speed", "smooth_foot", "tip_flicker", "lift", "still_air", "swirl",
                                       "thread_burn", "air_mixing", "vents", "vent_size", "fingers", "finger_gap",
                                       "sheltered", "persistence", "physics_hz"),
          "Calibration/Fuel": ("wood_gas", "gas_push", "flame_cooling", "soot_cooling", "wood_rate", "char_insulation",
                               "ember_heat", "wood_moisture"),
          "Calibration/Colour": ("core_temp", "tip_temp", "fresh_share", "gold_keep", "soot_opacity", "heart_contrast",
                                 "rim", "sheet_glow", "depth_shading", "streaks", "glow_contrast", "edge_falloff",
                                 "blue", "blue_speed", "flame_gain", "path_to_white", "highlight_tail"),
          "Calibration/Smoke": ("smoke_temp", "smoke_thin", "smoke_lit")}
P_JET = 176                    # (160 until the look's table filled: the jets sit after every named place)
P_SPAWN = P_JET + 8 * MAXJ
P_DMAP = P_SPAWN + 8 * 4        # the fire's depth, as a small map the gas reads (lf_depth writes it there)
DMW, DMH = 16, 12
P_BARK = P_DMAP + DMW * DMH    # per log, the band the sheets give its gas (lf_bark adds it up there, as a whole number)
P_LEN = P_BARK + 16
assert DOM_W == 1.0             # (lf_bark takes a bigger fire's scale from its box's width)

_DEFS = "".join(f"#define {k} {v}\n" for k, v in {
    "NL": NL, "VW": VW, "VH": VH, "GW": GW, "GH": GH, "EW": EW, "EH": EH, "LUTN": LUT_N,
    "P_JET": P_JET, "P_SPAWN": P_SPAWN, "P_DMAP": P_DMAP, "P_BARK": P_BARK, "DMW": DMW, "DMH": DMH, "MAX_LOGS": MAX_LOGS, "JK": JK}.items())
_DEFS += "".join(f"#define P_{k} {v}\n" for k, v in P_IDX.items())
_DEFS += (f"#define DOMW {DOM_W}f\n#define DOMH {DOM_H}f\n#define DOMX0 {X0}f\n#define VMAXC {VMAX}f\n"
          f"#define T_INJ {T_INJ}f\n#define T_IGN {T_IGN}f\n#define S_ST {S_ST}f\n#define HEATK {HEAT}f\n"
          f"#define T_SHEET {T_SHEET}f\n#define LUTMAX {LUT_MAX}f\n#define EMBER_EASE_R {LIGHT_EASE_S / EMBER_EASE_S}f\n#define ZWALL {ZW}f\n"
          f"#define ZL_INIT {{{', '.join(f'{z}f' for z in ZL)}}}\n#define SLW {3.0 / NL}f\n")
assert len(ZL) == NL and len(P_IDX) <= P_JET

NU, NV = 32, 16                # a log's fuel map: patches along it, and round it
BW, BD = 48, 32                # the ember bed's map on the hearth floor
BED = (-0.36, -0.24, 0.72, 0.48)   # ... which covers x0, z0, width, depth (metres)
_DEFS += (f"#define NU {NU}\n#define NV {NV}\n#define BW {BW}\n#define BD {BD}\n#define BEDX0 {BED[0]}f\n"
          f"#define BEDZ0 {BED[1]}f\n#define BEDW {BED[2]}f\n#define BEDD {BED[3]}f\n#define MAXCO {MAXCO}\n")
# The bed's char is counted in layers: 1 = BED_H metres of solid char over a cell of the bed's map.  What leaves a
# log (a volume of char) arrives as so many layers where it lands.  BIN, the bed's in-tray (lf_fuel puts, lf_bed
# takes): [BW x BD] what has landed on each cell since the bed's last step, [BW x BD] all that ever has (to check
# the books), [MAX_LOGS] all that has left each log slot (cm3), [MAX_LOGS] what blocks have dropped off it since
# the last tick (cm3: a block going is heard and seen).
BED_H = 0.015
BED_CELL = BED[2] / BW * BED[3] / BD * BED_H        # m3 of char in one layer on one cell
NBIN = 2 * BW * BD + 2 * MAX_LOGS
FS2 = 20                                            # lf_fsum's second record per log (the log's shape: see there)
_DEFS += f"#define BEDCELL {BED_CELL!r}f\n#define FS2 {FS2}\n"

# The fireplace (style): the numbers the kernels draw the place from, after the camera's in CP (see FIREPLACES).
_FP = ("KIND", "HASBACK", "Z0", "W0", "Z1", "W1", "H1", "R1", "Z2", "W2", "H2", "R2", "FY", "BEDW", "BEDZ0", "BEDZ1",
       "FOOTX", "FOOTZ", "MBACK", "MCHA", "MCHB", "MPLATE", "MFRONT", "MFLOOR", "MHEARTH", "BAND1", "MWALL", "BOUNCE",
       "NBOX", "TINT", "TINT_G", "TINT_B", "SOOT", "SOOTR", "BAND2", "MSURR",
       "CARVED", "NIN", "NVL", "ZF", "GRIDP", "GRIDW", "GRIDT", "GLOWH", "GLOWS", "FILL", "BREACH", "BEDR", "VBK", "MBACKR", "VKR", "VX", "LMP", *(f"LMP{i}" for i in range(1, 20)))
# where they start in CP; where the hearth's light back (FP_NVL x {x y z, its share of each of the three places})
# and the pieces (ironwork, stones, a chimneypiece's marble) start; how many of each there is room for
FP_AT, FP_VL, MAXVL, FP_BOX, MAXBOX = 8, 80, 6, 120, 72
_DEFS += (f"#define FP_AT {FP_AT}\n#define FP_BOX {FP_BOX}\n#define FP_VL {FP_VL}\n"
          + "".join(f"#define FP_{k} {i}\n" for i, k in enumerate(_FP)))

# A pixel's size at the fire (m), for the materials' finest grain: the last free number before the lights
FP_PXM = FP_VL - 1
assert len(_FP) <= FP_PXM
_DEFS += f"#define FP_PXM {FP_PXM}\n"

_SRC = HELPERS + MAP + _DEFS + r"""
// Half floats for the big per-frame buffers (flame light, the picture's pre-pass): half the bytes moved, maths in float.
#include <cuda_fp16.h>
struct __align__(8) h4 { __half2 a, b; };
__device__ __forceinline__ float4 ld4(const float4 v) { return v; }
__device__ __forceinline__ float4 ld4(const h4 v) {
    const float2 a = __half22float2(v.a), b = __half22float2(v.b); return make_float4(a.x, a.y, b.x, b.y);
}
__device__ __forceinline__ h4 pk4(const float4 f) {
    h4 r; r.a = __floats2half2_rn(f.x, f.y); r.b = __floats2half2_rn(f.z, f.w); return r;
}
// A half-float buffer read (HR) or written (HW) as float4: s[i] gives a float4; s[i] = float4 stores one.
struct HR { const h4* __restrict__ p; __device__ __forceinline__ float4 operator[](int i) const { return ld4(p[i]); } };
struct HW {
    h4* __restrict__ p;
    struct Ref { h4* q; __device__ __forceinline__ void operator=(const float4 f) const { *q = pk4(f); } };
    __device__ __forceinline__ Ref operator[](int i) const { return Ref{p + i}; }
};
__device__ __forceinline__ void hadd3(h4* e, const float3 c, const float w) {
    atomicAdd(&e->a, __floats2half2_rn(c.x * w, c.y * w)); atomicAdd(&e->b, __floats2half2_rn(c.z * w, 0.f));
}
// The slices: where each stands (z), which is nearest a point, and how much of one shows in front of the surface
// at a pixel (g = the depths of the pixel's four samples of the pile's picture).  SLW = how much of the fire one
// slice stands for, against one of three: its light and its smoke count for that much.
__device__ __forceinline__ float zl_of(int l) { const float z[NL] = ZL_INIT; return z[l]; }
__device__ __forceinline__ int slice_of(float z) {
    int b = 0; float d = 1e9f;
    for (int l = 0; l < NL; ++l) { const float e = fabsf(z - zl_of(l)); if (e < d) { d = e; b = l; } }
    return b;
}
__device__ __forceinline__ float slice_vis(float4 g, float zl) {
    return 0.25f * (smooth(-0.012f, 0.012f, zl - g.x) + smooth(-0.012f, 0.012f, zl - g.y)
                  + smooth(-0.012f, 0.012f, zl - g.z) + smooth(-0.012f, 0.012f, zl - g.w));
}

#define NT 32
#define FOR_CELLS for (int y = threadIdx.y; y < H; y += NT) for (int x = threadIdx.x; x < W; x += NT)

// ------------------------------------------------------------------ fields
__device__ __forceinline__ float2 vld(const float2* v, int l, int x, int y) {
    x = min(max(x, 0), VW - 1); y = min(max(y, 0), VH - 1); return v[(l * VH + y) * VW + x];
}
__device__ __forceinline__ float2 vbil(const float2* v, int l, float fx, float fy) {
    fx = fminf(fmaxf(fx - 0.5f, 0.f), VW - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), VH - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0, ux = 1.f - tx, uy = 1.f - ty;
    const float2* p = v + (l * VH + y0) * VW + x0;
    const float2 a = p[0], b = p[1], c = p[VW], d = p[VW + 1];
    return make_float2(uy * (ux * a.x + tx * b.x) + ty * (ux * c.x + tx * d.x),
                       uy * (ux * a.y + tx * b.y) + ty * (ux * c.y + tx * d.y));
}
template <typename S>
__device__ __forceinline__ float4 sld(const S s, int l, int x, int y) {
    x = min(max(x, 0), GW - 1); y = min(max(y, 0), GH - 1); return s[(l * GH + y) * GW + x];
}
// the scalars at continuous cell coords; beyond the open sides and top it is room air
template <typename S>
__device__ __forceinline__ float4 sbil(const S s, int l, float fx, float fy) {
    if (fx < 0.f || fx > (float)GW || fy < 0.f) return make_float4(0.f, 1.f, 0.f, 0.f);
    fx = fminf(fmaxf(fx - 0.5f, 0.f), GW - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), GH - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0, ux = 1.f - tx, uy = 1.f - ty;
    const int k = (l * GH + y0) * GW + x0;
    const float4 a = s[k], b = s[k + 1], c = s[k + GW], d = s[k + GW + 1];
    return make_float4(uy * (ux * a.x + tx * b.x) + ty * (ux * c.x + tx * d.x),
                       uy * (ux * a.y + tx * b.y) + ty * (ux * c.y + tx * d.y),
                       uy * (ux * a.z + tx * b.z) + ty * (ux * c.z + tx * d.z),
                       uy * (ux * a.w + tx * b.w) + ty * (ux * c.w + tx * d.w));
}
__device__ __forceinline__ float2 vclamp(float2 v) {
    const float m2 = v.x * v.x + v.y * v.y;
    if (!(m2 <= VMAXC * VMAXC)) {
        if (m2 == m2) { const float k = VMAXC * rsqrtf(m2); v.x *= k; v.y *= k; }
        else v = make_float2(0.f, 0.f);
    }
    return v;
}
template <typename T>
__device__ __forceinline__ float4 bil4(const T* v, float fx, float fy, int W, int H) {
    fx = fminf(fmaxf(fx - 0.5f, 0.f), W - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), H - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0, ux = 1.f - tx, uy = 1.f - ty;
    const T* p = v + y0 * W + x0;
    const float4 a = ld4(p[0]), b = ld4(p[1]), c = ld4(p[W]), d = ld4(p[W + 1]);
    return make_float4(uy * (ux * a.x + tx * b.x) + ty * (ux * c.x + tx * d.x),
                       uy * (ux * a.y + tx * b.y) + ty * (ux * c.y + tx * d.y),
                       uy * (ux * a.z + tx * b.z) + ty * (ux * c.z + tx * d.z),
                       uy * (ux * a.w + tx * b.w) + ty * (ux * c.w + tx * d.w));
}
// the black-body ramp: linear RGB (adapted, intensity folded in) at temperature th
__device__ __forceinline__ float3 lut(const float* __restrict__ L, float th) {
    float f = fminf(fmaxf(th * (1.f / LUTMAX), 0.f), 1.f) * (LUTN - 1.001f);
    const int i = (int)f; f -= i;
    const float* a = L + 4 * i;
    return make_float3(a[0] + (a[4] - a[0]) * f, a[1] + (a[5] - a[1]) * f, a[2] + (a[6] - a[2]) * f);
}


// vnoise's central differences e either way (e <= 0.5 lattice cells): (vnoise(u+e,w) - vnoise(u-e,w),
// vnoise(u,w+e) - vnoise(u,w-e)), the same numbers as those four calls, with each lattice hash taken once (9, not 16).
__device__ __forceinline__ float vmix(float a, float b, float c, float d, float x, float y) {
    const float fx = floorf(x), fy = floorf(y);
    float tx = x - fx, ty = y - fy;
    tx = tx * tx * (3.f - 2.f * tx); ty = ty * ty * (3.f - 2.f * ty);
    return (1.f - ty) * ((1.f - tx) * a + tx * b) + ty * ((1.f - tx) * c + tx * d);
}
__device__ __forceinline__ float2 vgrad(float u, float w, float e, unsigned sd) {
    const float um = u - e, up = u + e, wm = w - e, wp = w + e;
    const int X0 = (int)floorf(um), Y0 = (int)floorf(wm);
    const int kx = (int)floorf(up) - X0, ky = (int)floorf(wp) - Y0;     // 0 or 1
    const int ox = (int)floorf(u) - X0, oy = (int)floorf(w) - Y0;       // 0 or 1
    const float h00 = hash1(X0, Y0, sd), h01 = hash1(X0 + 1, Y0, sd), h02 = hash1(X0 + 2, Y0, sd);
    const float h10 = hash1(X0, Y0 + 1, sd), h11 = hash1(X0 + 1, Y0 + 1, sd), h12 = hash1(X0 + 2, Y0 + 1, sd);
    const float h20 = hash1(X0, Y0 + 2, sd), h21 = hash1(X0 + 1, Y0 + 2, sd), h22 = hash1(X0 + 2, Y0 + 2, sd);
    #define VQ(r, c, x, y) vmix(r ? (c ? h11 : h10) : (c ? h01 : h00), r ? (c ? h12 : h11) : (c ? h02 : h01), \
                                r ? (c ? h21 : h20) : (c ? h11 : h10), r ? (c ? h22 : h21) : (c ? h12 : h11), x, y)
    const float gx = VQ(oy, kx, up, w) - VQ(oy, 0, um, w);
    const float gy = VQ(ky, ox, u, wp) - VQ(0, ox, u, wm);
    #undef VQ
    return make_float2(gx, gy);
}
// ------------------------------------------------------------------ velocity step
// The room air's swirl (lf_vel's "curl of a potential"): it depends only on the place and the frame's clock, so it
// is worked out once a frame, not at each of the frame's physics steps (23 Dec), and lf_vel adds it.
extern "C" __global__
void lf_rturb(float2* __restrict__ rt, const float* __restrict__ P)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float cx = x + 0.5f, cy = y + 0.5f;
    {                                                           // curl of a potential that drifts up and churns
        const float k = P[P_TURBK], t = P[P_TIME];
        // one pattern through the depth of the fire, each sheet a cut a little further along it: sheets 7 cm
        // apart move together in the big slow swirls (0.4 of a swirl's width between them) and not in the smaller
        const float zn = (zl_of(l) - zl_of(0)) * k * (0.5f * VW / DOMW);
        const unsigned sd = 911u;
        // Out of doors the swirls are the wind's own, carried through on it (Taylor's frozen turbulence): the
        // pattern is read where the air now here was, upwind by the wind's run so far (P_WINDX, velocity cells;
        // the host wraps it every 16384 swirls).  Swirls that rolled in place were the "wafting air in waves".
        // (two copies of the same lines, so the still room's arithmetic is exactly as it was)
        float px, qx;
        const float py = cy * k + 0.9f * t + 0.6f * zn, qy = cy * k * 2.3f + 2.1f * t + 1.38f * zn;
        if (P[P_WINDX] != 0.f) {
            const float ox = cx - P[P_WINDX];
            px = ox * k + 0.8f * zn; qx = ox * k * 2.3f + 0.6f * t + 1.84f * zn;
        } else {
            px = cx * k + 0.8f * zn; qx = cx * k * 2.3f + 0.6f * t + 1.84f * zn;
        }
        const float e = 0.5f;
        const float2 gp = vgrad(px, py, e, sd), gq = vgrad(qx, qy, e, sd + 5u);
        const float dy = gp.y + 0.6f * gq.y, dx = gp.x + 0.6f * gq.x;
        rt[i] = make_float2(P[P_TURB] * dy, -P[P_TURB] * dx);
    }
}

// advect, buoyancy, draught, room turbulence, crack jets, damping
extern "C" __global__
void lf_vel(const float2* __restrict__ va, float2* __restrict__ vb, const h4* __restrict__ sc_,
            const float2* __restrict__ geo, const float* __restrict__ P, const float* __restrict__ pw,
            const float2* __restrict__ rt)
{
    const HR sc{sc_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float h = P[P_H];
    const float2 v = va[i];
    const float cx = x + 0.5f, cy = y + 0.5f;
    float2 vm = v;
    if (P[P_RK2] > 0.5f) vm = vbil(va, l, cx - 0.5f * h * v.x, cy - 0.5f * h * v.y);
    float2 r = vbil(va, l, cx - h * vm.x, cy - h * vm.y);
    const int si = (l * GH + 2 * y) * GW + 2 * x;
    const float T = 0.25f * (sc[si].z + sc[si + 1].z + sc[si + GW].z + sc[si + GW + 1].z);
    const float W = pw[i];                                      // the plume's warmth (lf_smoke): 0 indoors
    r.y -= P[P_BUOY] * (T + W) * h;                             // up is -y
    r.x += P[P_GUST0 + l] * (0.35f + 0.65f * (1.f - cy / VH)) * h;
    { const float2 t2 = rt[i]; r.x += t2.x * h; r.y += t2.y * h; }   // the room air's swirl (lf_rturb)
    if (P[P_PULA] > 0.f && T > 0.02f && geo[si].y >= 0.f) {
        // Puffing.  A real flame's top is pinched off and goes up as a piece, over and over: a ring of swirl born at
        // the flame's foot rides up it and necks it (Cetegen & Ahmed 1993: ~1.5 / sqrt(width) Hz).  The flicker
        // noise below can't make that and, turned up to try, it scrambled the tops instead (owner, 22 Dec: "flames
        // still look scrambled to me").  So the lift itself comes in a wave that starts at the wood and climbs at
        // about the gas's own speed: gas riding a crest is driven on, gas in a trough held back, and a tongue
        // stretches, necks and lets its top go.  Each tongue in its own time: the phase wanders across the fire
        // (~10 cm) and in time (~0.35 / s), and the sheets 7 cm apart are a little out of step.
        const float zn = (zl_of(l) - zl_of(0)) * (1.f / 0.07f);
        const float jx = vnoise(cx * (1.f / 25.6f) + 3.1f * zn, P[P_TIME] * 0.35f + 0.37f * zn, 7717u);
        const float ph = 6.2831853f * (P[P_PULPH] + 1.6f * jx) - P[P_PULK] * geo[si].y;
        r.y -= P[P_BUOY] * T * P[P_PULA] * __sinf(ph) * h;
    }
    if (P[P_TURB2] > 0.f && T > 0.03f) {
        // The third dimension's part.  A flat slice can't break its swirls into smaller ones (that takes vortex
        // stretching), so it runs smooth where a real flame is ragged.  The eddies are put in: curl noise at four
        // sizes (11, 7, 4.4 and 2.7 cm), each on a grid turned to its own angle (one upright grid printed its period on
        // fast tips: scallops, the "ribbed" look, 21 Dec).
        // Each size turns over at its own rate, as turbulence does (a time ~ size^2/3: 7, 9, 13 and 18 Hz at the
        // default Flicker speed), and evolves where it is.  It was every size at ~35-50 Hz, its pattern slid through
        // the gas besides: the forcing was new every frame or two, and the tops were wound into hooks and scrolls
        // and replaced, not carried (22 Dec: "scrambled", "scraggly").  Its strength no longer follows the rate:
        // the same Flicker is the same size of eddy, quick or slow.
        // The eddies are taller than wide (x 2.5): hot gas is stretched upward by its own lift, so a flame's eddies
        // push whole tongues up and down more than they fold them sideways (sideways arms and hooks were the
        // scrambled look; measured 22 Dec: holes torn in the flame 0.9 a frame against 1.2, tops jumping as much).
        // ... and they ride with the gas: the pattern is read where each bit of gas WAS when it was last renewed,
        // back along its own velocity: two copies a size, renewed in turn and cross-faded, so neither is ever seen
        // stretched far (advected noise: Neyret 2003).  A pattern that stands while the gas streams through prints
        // a standing ripple.
        const float t = P[P_TIME], rt = P[P_TURB2R];
        const unsigned sd = 4001u + 91u * l;
        const float SZ[4] = {9.0000f, 5.6000f, 3.5000f, 2.2000f}, CA[4] = {0.8776f, -0.1288f, -0.9710f, -0.4008f}, SA[4] = {0.4794f, 0.9917f, 0.2392f, -0.9162f};
        const float RF[4] = {0.2000f, 0.2683f, 0.3684f, 0.5040f}, AM[4] = {1.006f, 0.8683f, 0.7413f, 0.6338f}, OFS[4] = {0.f, 0.31f, 0.67f, 0.13f};
        const float ian = 1.f / 2.5f;
        float dx = 0.f, dy = 0.f;
        for (int o = 0; o < 4; ++o) {
            const float is = 1.f / SZ[o], e = 0.5f * is, rate = rt * RF[o], TRo = 1.f / rate;
            float ex = 0.f, ey = 0.f, w2 = 0.f;
            for (int c = 0; c < 2; ++c) {
                const float pc = t * rate + 0.5f * c + OFS[o], cyc = floorf(pc), f = pc - cyc, wt = 1.f - fabsf(2.f * f - 1.f);
                const float ox = cx - v.x * f * TRo, oy = (cy - v.y * f * TRo) * ian;
                const unsigned sc_ = sd + 977u * c + 131u * ((unsigned)cyc & 1023u) + 3u * o;
                w2 += wt * wt;
                const float2 g = vgrad((CA[o] * ox + SA[o] * oy) * is, (CA[o] * oy - SA[o] * ox) * is, e, sc_);
                ex += wt * (CA[o] * g.x - SA[o] * g.y); ey += wt * (SA[o] * g.x + CA[o] * g.y) * ian;
            }
            // (the same strength through the fade; a slower size acts longer, so it pushes as the square root of its rate)
            const float k = AM[o] * SZ[o] * sqrtf(rate * 35.f) * rsqrtf(fmaxf(w2, 1e-4f));
            dx += k * ex; dy += k * ey;
        }
        // (as strong as the gas is fast, up to 2 m/s: beyond that it would feed itself)
        const float sp = fminf(sqrtf(v.x * v.x + v.y * v.y), 2.0f / (DOMW / VW)) + 0.15f / (DOMW / VW);
        // ... and only once the gas is clear of the wood: a flame's foot is smooth and sits on its fuel, and it
        // breaks up as it climbs (geo.y = distance from the pile, scalar cells)
        // ... and goes on breaking up: a plume's turbulence grows with the distance it has risen, so the tips
        // flick where the body only wavers (owner, 21 Dec: "the top flickery parts should be more flickery")
        const float D2 = P[P_TURB2D] > 0.f ? P[P_TURB2D] : 41.f;
        const float up = (P[P_TURB2D] > 0.f ? smooth(0.2f * D2, D2, geo[si].y) : 1.f)
                       * (1.f + P[P_TURB2T] * smooth(D2, 3.f * D2, geo[si].y));
        const float a = P[P_TURB2] * sp * smooth(0.03f, 0.25f, T) * up;
        r.x += a * dy * h; r.y -= a * dx * h;
    }
    const int nj = (int)P[P_NJ];
    for (int j = 0; j < nj; ++j) {
        const float* J = P + P_JET + 8 * j;
        if ((int)J[0] != l) continue;
        const float dx = cx - 0.5f * J[1], dy = cy - 0.5f * J[2];
        const float q = (dx * dx + dy * dy) * 4.f * J[3];
        if (q < 9.f) { const float g = __expf(-q); r.x += g * J[4] * h; r.y += g * J[5] * h; }
    }
    // The wind (out of doors): not a push but the far field the air relaxes to, as the still room's is 0.  Faster
    // aloft (a straight ramp, half at the floor: its vorticity is even, so confinement adds nothing to it), the
    // same in every sheet.  The cold air takes it at once, the hot column slowly; the lean, the bent plume and
    // the smoke and sparks carried downwind are the gas's own motion in it.  0 indoors (the arithmetic as before).
    const float Ux = P[P_WIND] != 0.f ? P[P_WIND] * (0.5f + 0.5f * (1.f - cy / VH)) : 0.f;
    {                                                           // still room air drags; the hot plume runs free
        const float dk = P[P_VDAMP] * __expf(-P[P_VCOLD] * (1.f - smooth(0.04f, 0.3f, T + 8.f * W)) * h);
        if (Ux != 0.f) r.x = Ux + (r.x - Ux) * dk; else r.x *= dk;
        r.y *= dk;
        // Gas close to the wood, and in among the logs, is held back by it: a flame in the body of the fire rolls
        // and licks; it is the open flame above that races (owner, 21 Dec: "flames within fire are subject to less
        // urgent dynamics").  geo.y = distance from the pile, scalar cells.
        const float dw = geo[si].y;
        if (dw > 0.f && P[P_WDRAG] > 0.f) {
            const float kw = __expf(-P[P_WDRAG] * __expf(-dw * P[P_WDRAGR]) * h);
            r.x *= kw; r.y *= kw;
        }
        // the open faces: a sponge for the box's sloshing (across the top only sideways: the plume leaves freely)
        const float es = fmaxf(1.f - cx * (1.f / (0.10f * VW)), 1.f - (VW - cx) * (1.f / (0.10f * VW)));
        const float et = 1.f - cy * (1.f / (0.10f * VH));
        const float ks = __expf(-P[P_SPONGE] * fmaxf(es, 0.f) * h);
        if (Ux != 0.f) r.x = Ux + (r.x - Ux) * (ks * __expf(-P[P_SPONGE] * fmaxf(et, 0.f) * h));
        else r.x *= ks * __expf(-P[P_SPONGE] * fmaxf(et, 0.f) * h);
        r.y *= ks;
    }
    if (P[P_XV] > 0.f) {                                        // the sheets are cuts through one body of gas:
        // its slow movement is common to them (the quick eddies are forced faster than this draws them together)
        float2 nb = make_float2(0.f, 0.f); float n = 0.f;
        if (l > 0 && geo[si - GH * GW].y >= 0.f) { nb.x += va[i - VH * VW].x; nb.y += va[i - VH * VW].y; n += 1.f; }
        if (l < NL - 1 && geo[si + GH * GW].y >= 0.f) { nb.x += va[i + VH * VW].x; nb.y += va[i + VH * VW].y; n += 1.f; }
        if (n > 0.f) { r.x += (nb.x / n - r.x) * P[P_XV]; r.y += (nb.y / n - r.y) * P[P_XV]; }
    }
    if (geo[si].y < 0.f) { r.x *= P[P_SOLID]; r.y *= P[P_SOLID]; }   // inside a log's section: thick going
    if (y == VH - 1) r.y = fminf(r.y, 0.f);
    vb[i] = vclamp(r);
}

__device__ __forceinline__ float curl_at(const float2* v, int l, int x, int y) {
    return 0.5f * ((vld(v, l, x + 1, y).y - vld(v, l, x - 1, y).y) - (vld(v, l, x, y + 1).x - vld(v, l, x, y - 1).x));
}
// vorticity confinement, stronger in the hot gas
extern "C" __global__
void lf_conf(const float2* __restrict__ vb, float2* __restrict__ va, const h4* __restrict__ sc_,
             const float* __restrict__ P)
{
    const HR sc{sc_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float h = P[P_H];
    const float wc = curl_at(vb, l, x, y);
    const float wl = fabsf(curl_at(vb, l, x - 1, y)), wr = fabsf(curl_at(vb, l, x + 1, y));
    const float wu = fabsf(curl_at(vb, l, x, y - 1)), wd = fabsf(curl_at(vb, l, x, y + 1));
    float fx = 0.5f * (wr - wl), fy = 0.5f * (wd - wu);
    const int si = (l * GH + 2 * y) * GW + 2 * x;
    const float T = sc[si].z;
    const float k = (P[P_EPS0] + P[P_EPS1] * fminf(T, 1.f)) * wc / (sqrtf(fx * fx + fy * fy) + 1e-3f);
    float2 o = vb[i];
    {                                                           // gas at flame heat is ~20 x as viscous as room air
        const float nu = fminf(P[P_VISC] * T * sqrtf(T) * h, 0.2f);
        const float2 a = vld(vb, l, x - 1, y), b = vld(vb, l, x + 1, y), c = vld(vb, l, x, y - 1), d = vld(vb, l, x, y + 1);
        const float lx = a.x + b.x + c.x + d.x - 4.f * o.x, ly = a.y + b.y + c.y + d.y - 4.f * o.y;
        o.x += nu * lx; o.y += nu * ly;
        // The hourglass filter (EmberGen's name for it).  Cell-centred velocities have a pattern the pressure step
        // cannot see: alternate cells pushing opposite ways.  A fourth difference takes that out and leaves
        // anything four cells across or more almost untouched (at full strength: x 0 at two cells, x 0.98 at eight).
        const float2 a2 = vld(vb, l, x - 2, y), b2 = vld(vb, l, x + 2, y), c2 = vld(vb, l, x, y - 2), d2 = vld(vb, l, x, y + 2);
        const float2 c0 = vb[i];
        const float kh = P[P_HOURG] * (1.f / 16.f);
        o.x -= kh * (a2.x + b2.x + c2.x + d2.x - 4.f * (a.x + b.x + c.x + d.x) + 12.f * c0.x);
        o.y -= kh * (a2.y + b2.y + c2.y + d2.y - 4.f * (a.y + b.y + c.y + d.y) + 12.f * c0.y);
    }
    o.x += fy * k * h; o.y -= fx * k * h;
    if (y == VH - 1) o.y = fminf(o.y, 0.f);
    va[i] = vclamp(o);
}
extern "C" __global__
void lf_conf_r(const float2* __restrict__ vb, float2* __restrict__ va, const h4* __restrict__ sc_,
             const float* __restrict__ P)
{
    const HR sc{sc_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float h = P[P_H];
    const float wc = curl_at(vb, l, x, y);
    const float wl = fabsf(curl_at(vb, l, x - 1, y)), wr = fabsf(curl_at(vb, l, x + 1, y));
    const float wu = fabsf(curl_at(vb, l, x, y - 1)), wd = fabsf(curl_at(vb, l, x, y + 1));
    float fx = 0.5f * (wr - wl), fy = 0.5f * (wd - wu);
    const int si = (l * GH + 2 * y) * GW + 2 * x;
    const float T = sc[si].z;
    const float k = (P[P_EPS0] + P[P_EPS1] * fminf(T, 1.f)) * wc / (sqrtf(fx * fx + fy * fy) + 1e-3f);
    float2 o = vb[i];
    {                                                           // gas at flame heat is ~20 x as viscous as room air
        const float nu = fminf(P[P_VISC] * T * sqrtf(T) * h, 0.2f);
        const float2 a = vld(vb, l, x - 1, y), b = vld(vb, l, x + 1, y), c = vld(vb, l, x, y - 1), d = vld(vb, l, x, y + 1);
        const float lx = a.x + b.x + c.x + d.x - 4.f * o.x, ly = a.y + b.y + c.y + d.y - 4.f * o.y;
        const float nref = P[P_NREF];
        if (nref <= 1.01f) { o.x += nu * lx; o.y += nu * ly; }
        else {
            // Fewer steps than the reference rate.  A bilinear trace-back smooths as a diffusion number of 1/12 a
            // step each way (the mean of f (1 - f) / 2 over where it lands), so the velocity is short of nref - 1
            // of those; and the viscosity's own number (not clamped at the reference rate) would pass what one
            // explicit step can do.  Both are given as two steps of half each: (1 + k L)^2 = 1 + 2 k L + k^2 L L.
            const float cfl = h * sqrtf(o.x * o.x + o.y * o.y);
            const float kk = fminf(0.5f * (P[P_VISC] * T * sqrtf(T) * h + (nref - 1.f) * (1.f / 12.f) * fminf(cfl, 1.f)), 0.24f);
            const float2 e0 = vld(vb, l, x - 1, y - 1), e1 = vld(vb, l, x + 1, y - 1), e2 = vld(vb, l, x - 1, y + 1), e3 = vld(vb, l, x + 1, y + 1);
            const float2 f0 = vld(vb, l, x - 2, y), f1 = vld(vb, l, x + 2, y), f2 = vld(vb, l, x, y - 2), f3 = vld(vb, l, x, y + 2);
            const float l2x = f0.x + f1.x + f2.x + f3.x + 2.f * (e0.x + e1.x + e2.x + e3.x) - 8.f * (a.x + b.x + c.x + d.x) + 20.f * o.x;
            const float l2y = f0.y + f1.y + f2.y + f3.y + 2.f * (e0.y + e1.y + e2.y + e3.y) - 8.f * (a.y + b.y + c.y + d.y) + 20.f * o.y;
            o.x += 2.f * kk * lx + kk * kk * l2x; o.y += 2.f * kk * ly + kk * kk * l2y;
        }
        // The hourglass filter (EmberGen's name for it).  Cell-centred velocities have a pattern the pressure step
        // cannot see: alternate cells pushing opposite ways.  A fourth difference takes that out and leaves
        // anything four cells across or more almost untouched (at full strength: x 0 at two cells, x 0.98 at eight).
        const float2 a2 = vld(vb, l, x - 2, y), b2 = vld(vb, l, x + 2, y), c2 = vld(vb, l, x, y - 2), d2 = vld(vb, l, x, y + 2);
        const float2 c0 = vb[i];
        const float kh = P[P_HOURG] * (1.f / 16.f);
        o.x -= kh * (a2.x + b2.x + c2.x + d2.x - 4.f * (a.x + b.x + c.x + d.x) + 12.f * c0.x);
        o.y -= kh * (a2.y + b2.y + c2.y + d2.y - 4.f * (a.y + b.y + c.y + d.y) + 12.f * c0.y);
    }
    o.x += fy * k * h; o.y -= fx * k * h;
    if (y == VH - 1) o.y = fminf(o.y, 0.f);
    va[i] = vclamp(o);
}

// divergence, less the expansion of the gas that burnt this step
extern "C" __global__
void lf_div(const float2* __restrict__ va, float* __restrict__ dv, const h4* __restrict__ sc_,
            const float2* __restrict__ q, const float* __restrict__ P)
{
    const HR sc{sc_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float2 C = va[i];
    const float L = x > 0 ? va[i - 1].x : C.x, R = x < VW - 1 ? va[i + 1].x : C.x;
    const float U = y > 0 ? va[i - VW].y : C.y, D = y < VH - 1 ? va[i + VW].y : -C.y;
    const int si = (l * GH + 2 * y) * GW + 2 * x;
    const float T = 0.25f * (sc[si].z + sc[si + 1].z + sc[si + GW].z + sc[si + GW + 1].z);
    const float Q = 0.25f * (q[si].x + q[si + 1].x + q[si + GW].x + q[si + GW + 1].x);
    const float V = 0.25f * (q[si].y + q[si + 1].y + q[si + GW].y + q[si + GW + 1].y);
    dv[i] = 0.5f * (R - L + D - U) - P[P_KAPPA] * Q / (0.2f + T) - V;
}

// one Jacobi sweep: open sides and top (p = 0 on the face), a wall below
extern "C" __global__
void lf_jacobi(const float* __restrict__ p0, float* __restrict__ p1, const float* __restrict__ dv)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int y = yy % VH, i = yy * VW + x;
    const float C = p0[i];
    const float L = x > 0 ? p0[i - 1] : -C, R = x < VW - 1 ? p0[i + 1] : -C;
    const float U = y > 0 ? p0[i - VW] : -C, D = y < VH - 1 ? p0[i + VW] : C;
    p1[i] = (L + R + U + D - dv[i]) * 0.25f;
}

// JK Jacobi sweeps in one launch, the same arithmetic as JK launches of lf_jacobi.  The solver was 104 launches a
// frame and the launches were the frame's cost (the host's, not the GPU's).  Each block of 16 x 16 cells takes its
// tile with a rim JK cells wide into shared memory and sweeps it JK times: a cell k cells in from the tile's edge
// is right after k sweeps, so the block's own cells are right after JK.  Launch with blocks of (16, 16); VW and VH
// are multiples of 16, so a block lies in one slice.
#define JT (16 + 2 * JK)
// The pressure across the fire.  Jacobi sweeps carry pressure a cell a sweep, and a fire is hundreds of cells
// wide: what makes it draw air in at its foot and pull its flames into one column (the low pressure under the
// whole rising body of gas) is the longest wavelength there is, and the sweeps never reached it (measured 21 Dec:
// 92-97 % of it missing each step).  So each step the pressure's error is first solved on a grid 8 times coarser,
// CW x CH a sheet, where the fire is 32 cells wide: what the fine pressure still lacks, summed over each 8 x 8
// block (the sum of a Laplacian over a block is the flow through its edges), is that grid's right-hand side, and
// red-black over-relaxation in shared memory solves it, one thread block a sheet, one launch.  The first fine
// sweep adds it in as it loads (cbil); the fine sweeps then do the short wavelengths, as they always did.
// The same walls: open sides and top (p = 0 on the face), a wall below.  (Two-grid correction: Brandt 1977;
// for smoke on a GPU, Molemaker et al. 2008, McAdams et al. 2010.)
#define CW (VW / 8)
#define CH (VH / 8)
#define NSOR 28
extern "C" __global__
void lf_coarse(const float* __restrict__ p, const float* __restrict__ dv, float* __restrict__ ec)
{
    __shared__ float E[CH * CW];
    const int l = blockIdx.x, cx = threadIdx.x, cy = threadIdx.y, ci = cy * CW + cx;
    const float* pl = p + l * VH * VW; const float* dl = dv + l * VH * VW;
    const int x0 = cx * 8, y0 = cy * 8;
    float rhs = 0.f;
    for (int k = 0; k < 8; ++k) {
        const float* row = dl + (y0 + k) * VW + x0;
        rhs += row[0] + row[1] + row[2] + row[3] + row[4] + row[5] + row[6] + row[7];
        const int yy = (y0 + k) * VW, xx = x0 + k;
        const float a = pl[yy + x0], b = pl[yy + x0 + 7], c = pl[y0 * VW + xx], d = pl[(y0 + 7) * VW + xx];
        rhs -= (x0 > 0 ? pl[yy + x0 - 1] : -a) - a;
        rhs -= (x0 + 8 < VW ? pl[yy + x0 + 8] : -b) - b;
        rhs -= (y0 > 0 ? pl[(y0 - 1) * VW + xx] : -c) - c;
        rhs -= (y0 + 8 < VH ? pl[(y0 + 8) * VW + xx] : d) - d;
    }
    // an open face's ghost is minus the cell, the wall's is the cell itself: they go into the diagonal
    const float diag = 4.f + (cx == 0) + (cx == CW - 1) + (cy == 0) - (cy == CH - 1);
    E[ci] = 0.f;
    __syncthreads();
    for (int it = 0; it < 2 * NSOR; ++it) {
        if (((cx + cy + it) & 1) == 0) {
            const float s = (cx > 0 ? E[ci - 1] : 0.f) + (cx < CW - 1 ? E[ci + 1] : 0.f)
                          + (cy > 0 ? E[ci - CW] : 0.f) + (cy < CH - 1 ? E[ci + CW] : 0.f);
            E[ci] += 1.8f * ((s - rhs) / diag - E[ci]);
        }
        __syncthreads();
    }
    ec[l * CH * CW + ci] = E[ci];
}
__device__ __forceinline__ float cfetch(const float* __restrict__ e, int cx, int cy) {
    float s = 1.f;
    if (cx < 0) { cx = 0; s = -s; } else if (cx >= CW) { cx = CW - 1; s = -s; }
    if (cy < 0) { cy = 0; s = -s; } else if (cy >= CH) cy = CH - 1;
    return s * e[cy * CW + cx];
}
// the coarse grid's answer at fine cell (x, y) of its sheet
__device__ __forceinline__ float cbil(const float* __restrict__ e, int x, int y) {
    const float fx = (x + 0.5f) * 0.125f - 0.5f, fy = (y + 0.5f) * 0.125f - 0.5f;
    const float gx = floorf(fx), gy = floorf(fy), tx = fx - gx, ty = fy - gy;
    const int i0 = (int)gx, j0 = (int)gy;
    return (1.f - ty) * ((1.f - tx) * cfetch(e, i0, j0) + tx * cfetch(e, i0 + 1, j0))
         + ty * ((1.f - tx) * cfetch(e, i0, j0 + 1) + tx * cfetch(e, i0 + 1, j0 + 1));
}
extern "C" __global__
void lf_jacobik(const float* __restrict__ p0, float* __restrict__ p1, const float* __restrict__ dv,
                const float* __restrict__ ec, const int add)
{
    __shared__ float A[JT * JT], B[JT * JT], Dv[JT * JT];
    const int bx = blockIdx.x * 16 - JK, by = blockIdx.y * 16 - JK;
    const int ylo = ((blockIdx.y * 16) / VH) * VH, yhi = ylo + VH;
    const int tid = threadIdx.y * 16 + threadIdx.x;
    for (int c = tid; c < JT * JT; c += 256) {
        const int gx = bx + c % JT, gy = by + c / JT;
        const bool in = gx >= 0 && gx < VW && gy >= ylo && gy < yhi;
        float v = in ? p0[gy * VW + gx] : 0.f;
        if (in && add) v += cbil(ec + (ylo / VH) * CH * CW, gx, gy - ylo);     // (the first launch: lf_coarse's part)
        A[c] = v; B[c] = v; Dv[c] = in ? dv[gy * VW + gx] : 0.f;
    }
    __syncthreads();
    for (int it = 0; it < JK; ++it) {
        const float* s = (it & 1) ? B : A; float* d = (it & 1) ? A : B;
        for (int c = tid; c < JT * JT; c += 256) {
            const int tx = c % JT, ty = c / JT, gx = bx + tx, gy = by + ty;
            if (tx <= it || tx >= JT - 1 - it || ty <= it || ty >= JT - 1 - it) continue;   // not right any more
            if (gx < 0 || gx >= VW || gy < ylo || gy >= yhi) continue;
            const float C = s[c];
            const float L = gx > 0 ? s[c - 1] : -C, R = gx < VW - 1 ? s[c + 1] : -C;
            const float U = gy > ylo ? s[c - JT] : -C, D = gy < yhi - 1 ? s[c + JT] : C;
            d[c] = (L + R + U + D - Dv[c]) * 0.25f;
        }
        __syncthreads();
    }
    const int c = (JK + threadIdx.y) * JT + JK + threadIdx.x;
    p1[(by + JK + threadIdx.y) * VW + bx + JK + threadIdx.x] = (JK & 1) ? B[c] : A[c];
}

extern "C" __global__
void lf_proj(const float2* __restrict__ va, float2* __restrict__ vb, const float* __restrict__ p)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int y = yy % VH, i = yy * VW + x;
    const float C = p[i];
    const float L = x > 0 ? p[i - 1] : -C, R = x < VW - 1 ? p[i + 1] : -C;
    const float U = y > 0 ? p[i - VW] : -C, D = y < VH - 1 ? p[i + VW] : C;
    float2 o = va[i];
    o.x -= 0.5f * (R - L); o.y -= 0.5f * (D - U);
    if (y == VH - 1) o.y = fminf(o.y, 0.f);
    vb[i] = vclamp(o);
}

// ------------------------------------------------------------------ the fire's depth
// How big a flame is follows from how fast air reaches its fuel.  In the plane of a sheet the gas's own motion
// brings it; from the third dimension it is put in at a rate (O3), and at one rate for every fire, every flame
// burnt out in the same third of a second: 0.33-0.41 m of flame over the fuel whether the fire gave off 39 l/s of
// gas (the Victorian grate) or 212 (a bonfire with three logs more), measured 21 Dec.  A real flame ends where
// it has drawn in the air its fuel needs, and the air comes in through the fire's outside (Thomas 1963;
// Heskestad 1983: L = 0.235 Q^2/5 - 1.02 D): to the gas in the middle of a fire it has the fire's depth to cross,
// so it comes as speed over that depth (the entrainment of a plume: Morton, Taylor and Turner 1956).  A deep fire's
// flames must rise further to find their air: they stand tall, lean on one another and go up as one column
// (flames starved between their neighbours merge and lengthen: Thomas, Baldwin and Heselden 1965); a thin
// fire, all outside, burns out low.  The depth here is the sheets that hold fire at a place, counted over
// blocks of 1/16 of the box (a tongue in one sheet is rarely over a tongue in the next, cell for cell), eased
// over 0.3 s; the gas reads XDEPTH / depth, the room air's rate against the brick hearth's.  One small block.
extern "C" __global__
void lf_depth(const h4* __restrict__ sc_, float* __restrict__ dm, float* __restrict__ P)
{
    const HR sc{sc_};
    const int cx = threadIdx.x, cy = threadIdx.y, bw = GW / DMW, bh = GH / DMH, k = cy * DMW + cx;
    float n = 0.f;
    for (int l = 0; l < NL; ++l) {
        float t = 0.f;
        for (int j = 2; j < bh; j += 4) for (int i = 2; i < bw; i += 4)
            t += sc[(l * GH + cy * bh + j) * GW + cx * bw + i].z;
        n += smooth(0.02f, 0.10f, t * (16.f / (bw * bh)));
    }
    const float d = dm[k] + (fmaxf(n, 1.f) - dm[k]) * P[P_XDK];
    dm[k] = d;
    P[P_DMAP + k] = P[P_XDEPTH] > 0.f ? P[P_XDEPTH] / d : 1.f;
}

// ------------------------------------------------------------------ scalars: fuel, air, temperature, soot
// the gas's velocity for a scalar cell, in scalar cells / s: at the mid-point of the path it came along this step
__device__ __forceinline__ float2 svel(const float2* __restrict__ vel, int l, int x, int y, const float* __restrict__ P) {
    const float cx = x + 0.5f, cy = y + 0.5f;
    float2 u = vbil(vel, l, cx * 0.5f, cy * 0.5f);
    if (P[P_RK2] > 0.5f) u = vbil(vel, l, (cx - P[P_H] * u.x) * 0.5f, (cy - P[P_H] * u.y) * 0.5f);   // half a step back
    return make_float2(2.f * u.x, 2.f * u.y);
}
__device__ __forceinline__ float gsrc(const float2* __restrict__ geo, int l, float fx, float fy) {
    fx = fminf(fmaxf(fx - 0.5f, 0.f), GW - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), GH - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0;
    const float2* p = geo + (l * GH + y0) * GW + x0;
    return (1.f - ty) * ((1.f - tx) * p[0].x + tx * p[1].x) + ty * ((1.f - tx) * p[GW].x + tx * p[GW + 1].x);
}
// how freely the wood's surface gives off gas at x (cells) now: patches that wander along the logs
__device__ __forceinline__ float2 seep(float cx, int l, const float* __restrict__ P) {
    const float t = P[P_TIME], xm = cx * (DOMW / GW);
    const unsigned sd = (unsigned)P[P_SEED] + 131u * l;
    const float n1 = vnoise(xm * 9.f + 31.7f * l, t * 0.21f + 5.3f * l, sd);
    const float n2 = vnoise(xm * 34.f, t * 0.95f + 2.1f * l, sd + 7u);
    const float thr = P[P_THR];
    // Wood does not give its gas off evenly along its length: it vents from spots (cracks, ends, where the char
    // has opened), and a flame is a tongue from each, with dark between.  Given off evenly, the gas comes up as a
    // curtain, and is drawn as a slab (owner, 21 Dec, against real frames: "still MUCH too block colour").  So:
    // spots a couple of centimetres across, wandering slowly, and as much gas in all as before.
    const float n3 = vnoise(xm * P[P_VENTX] + 11.3f * l, t * 0.27f + 1.7f * l, sd + 13u);
    const float vent = 1.f - P[P_VENT] + P[P_VENT] * 2.4f * smooth(0.50f, 0.60f, n3);
    return make_float2(smooth(thr - 0.16f, thr + 0.16f, 0.68f * n1 + 0.32f * n2) * (0.55f + 0.9f * n2) * vent, n2);
}
// MacCormack, forward half
extern "C" __global__
void lf_sca(const h4* __restrict__ sa_, h4* __restrict__ sb_, const float2* __restrict__ vel,
            const float* __restrict__ P)
{
    const HR sa{sa_}; const HW sb{sb_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= GW || yy >= GH * NL) return;
    const int l = yy / GH, y = yy - l * GH;
    const float h = P[P_H];
    const float2 u = svel(vel, l, x, y, P);
    sb[yy * GW + x] = sbil(sa, l, x + 0.5f - h * u.x, y + 0.5f - h * u.y);
}
// MacCormack, the correction (limited to what was upstream), then: fuel from the logs, burning, soot, cooling
extern "C" __global__
void lf_scb(const h4* __restrict__ sa_, const h4* __restrict__ sb_, h4* __restrict__ so_,
            float2* __restrict__ qo, const float2* __restrict__ vel, const float2* __restrict__ geo,
            const float* __restrict__ P, const float4* __restrict__ gsm)
{
    const HR sa{sa_}, sb{sb_}; const HW so{so_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= GW || yy >= GH * NL) return;
    const int l = yy / GH, y = yy - l * GH, i = yy * GW + x;
    const float h = P[P_H];
    {   // Most of a sheet is still room air, far from wood and flame: nothing happens there but the last trace of
        // warmth leaving.  Those cells take this short way (a fifth of the reads, none of the chemistry).
        const float4 r0 = sb[i]; const float2 g0 = geo[i];
        if (r0.x < 1e-3f && r0.z < 0.02f && r0.w < 1e-3f && g0.x <= 0.f && g0.y > 20.f && y < GH - 24) {
            const float4 a = sld(sb, l, x - 1, y), b = sld(sb, l, x + 1, y), c = sld(sb, l, x, y - 1),
                         d = sld(sb, l, x, y + 1);
            float mf = fmaxf(fmaxf(a.x, b.x), fmaxf(c.x, d.x)), mt = fmaxf(fmaxf(a.z, b.z), fmaxf(c.z, d.z));
            if (P[P_XZ] > 0.f) {
                if (l > 0) { const float4 n = sa[i - GH * GW]; mf = fmaxf(mf, fmaxf(n.x, n.w)); mt = fmaxf(mt, n.z); }
                if (l < NL - 1) { const float4 n = sa[i + GH * GW]; mf = fmaxf(mf, fmaxf(n.x, n.w)); mt = fmaxf(mt, n.z); }
            }
            if (mf < 1e-3f && mt < 0.02f) {
                const float k = __expf(-P[P_O3] * h);
                so[i] = make_float4(r0.x * k, fminf(1.f - (1.f - r0.y) * k, 1.f), r0.z * k, r0.w * k);
                qo[i] = make_float2(0.f, 0.f);
                return;
            }
        }
    }
    const float2 u = svel(vel, l, x, y, P);
    const float cx = x + 0.5f, cy = y + 0.5f;
    const float bx = cx - h * u.x, by = cy - h * u.y;
    float4 r = sb[i];
    if (bx >= 0.5f && bx <= GW - 0.5f && by >= 0.5f) {
        const float4 bar = sbil(sb, l, cx + h * u.x, cy + h * u.y), phi = sa[i];
        // the correction only where the gas moves a few cells a step: at speed it leaves chevrons
        const float cfl = h * sqrtf(u.x * u.x + u.y * u.y);
        const float km = 0.5f * fminf(P[P_MACK] / fmaxf(cfl, 1e-3f), 1.f);
        r.x += km * (phi.x - bar.x); r.y += km * (phi.y - bar.y);
        r.z += km * (phi.z - bar.z); r.w += km * (phi.w - bar.w);
        const int x0 = (int)floorf(bx - 0.5f), y0 = (int)floorf(by - 0.5f);
        const float4 a = sld(sa, l, x0, y0), b = sld(sa, l, x0 + 1, y0), c = sld(sa, l, x0, y0 + 1),
                     d = sld(sa, l, x0 + 1, y0 + 1);
        r.x = fminf(fmaxf(r.x, fminf(fminf(a.x, b.x), fminf(c.x, d.x))), fmaxf(fmaxf(a.x, b.x), fmaxf(c.x, d.x)));
        r.y = fminf(fmaxf(r.y, fminf(fminf(a.y, b.y), fminf(c.y, d.y))), fmaxf(fmaxf(a.y, b.y), fmaxf(c.y, d.y)));
        r.z = fminf(fmaxf(r.z, fminf(fminf(a.z, b.z), fminf(c.z, d.z))), fmaxf(fmaxf(a.z, b.z), fmaxf(c.z, d.z)));
        r.w = fminf(fmaxf(r.w, fminf(fminf(a.w, b.w), fminf(c.w, d.w))), fmaxf(fmaxf(a.w, b.w), fmaxf(c.w, d.w)));
    }
    if (P[P_DIFF] > 0.f) {
        // Heat and the gases diffuse, ~20 x faster at flame heat than in room air.  It is what ends a flame: a
        // thread of fuel a few mm thick meets its air and is gone in hundredths of a second, a thick pocket lasts
        // long enough to come away.  (Soot is particles: it does not.)
        const float4 c0 = sb[i], a = sld(sb, l, x - 1, y), b = sld(sb, l, x + 1, y), c = sld(sb, l, x, y - 1),
                     d = sld(sb, l, x, y + 1);
        const float Ta = 1.f + 4.67f * fmaxf(c0.z, 0.f);
        const float kd = fminf(P[P_DIFF] * Ta * sqrtf(Ta), 0.22f);
        r.x += kd * (a.x + b.x + c.x + d.x - 4.f * c0.x);
        r.y += kd * (a.y + b.y + c.y + d.y - 4.f * c0.y);
        r.z += kd * (a.z + b.z + c.z + d.z - 4.f * c0.z);
    }
    float F = r.x, O = r.y, T = r.z, S = r.w;
    if (!(F == F && O == O && T == T && S == S)) { F = 0.f; O = 1.f; T = 0.f; S = 0.f; }
    const float2 g = geo[i];
    if (g.y < -1.f) { F = 0.f; S = 0.f; T *= 0.5f; }             // inside the wood
    float vol = 0.f;
    // Sources are met along the gas's path this step, not only where it lands.  Gas leaves the wood at several
    // cells a step: with the source read only at the landing cell, gas that crossed the seeping band between two
    // steps got nothing, and the flame above came out in rungs one step's travel apart.
    const float px = cx - bx, py = cy - by;
    const float plen = sqrtf(px * px + py * py);
    const int ns = P[P_PATH] > 0.5f ? min(8, 1 + (int)(plen * (1.f / 1.5f))) : 1;
    float acc = 0.f;
    for (int k = 0; k < ns; ++k) {
        const float f = ns > 1 ? (k + 0.5f) / ns : 1.f;
        const float sx = bx + f * px, sy = by + f * py;
        const float gk = ns > 1 ? gsrc(geo, l, sx, sy) : g.x;
        if (gk > 0.004f) acc += gk;                               // (geo.x is what that patch of wood gives off)
    }
    const float4 gm = gsm[i];
    if (acc > 0.f) {                                              // the wood's surface, giving off its gas
        const float inj = 1.f - __expf(-(P[P_FUEL] + P[P_PUFF]) * acc * (1.f / ns) * h);
        const float Tj = fminf(gm.z, 0.5f);                       // ... at the wood's own heat: cool wood smokes unlit
        F += (1.f - F) * inj; O *= 1.f - inj; T += fmaxf(Tj - T, 0.f) * inj;
    }
    if (g.x > 0.004f) vol = (P[P_VOL] + 0.6f * P[P_PUFF]) * g.x;  // the gas pushes out of the wood
    const float glw = gm.w * g.x / P[P_FCOG];                     // the char burning here (lf_src)
    if (glw > 0.003f) {                                           // glowing char warms the air on it, and uses it
        const float k = 1.f - __expf(-40.f * glw * h);
        T += fmaxf(gm.z - T, 0.f) * k; O -= 0.4f * O * k;
    }
    const int nj = (int)P[P_NJ];
    for (int j = 0; j < nj; ++j) {
        const float* J = P + P_JET + 8 * j;
        if ((int)J[0] != l) continue;
        const float dx = cx - J[1], dy = cy - J[2];
        const float w = (dx * dx + dy * dy) * J[3];
        const float reach = 3.f / sqrtf(J[3]) + plen;
        if (dx * dx + dy * dy < reach * reach) {
            float gj = 0.f;
            for (int k = 0; k < ns; ++k) {
                const float f = ns > 1 ? (k + 0.5f) / ns : 1.f;
                const float ex = bx + f * px - J[1], ey = by + f * py - J[2];
                gj += __expf(-fminf((ex * ex + ey * ey) * J[3], 30.f));
            }
            gj *= 1.f / ns;
            const float inj = 1.f - __expf(-J[6] * gj * h);
            F += (1.f - F) * inj; O *= 1.f - inj; T += fmaxf(J[7] - T, 0.f) * inj;
            if (w < 9.f) vol += 0.35f * J[6] * __expf(-w);
        }
    }
    float q = 0.f;
    if (T > T_IGN) {                                              // fuel burns where it meets air
        const float d = fminf(F, O * (1.f / S_ST)) * P[P_KB];
        F -= d; O -= d * S_ST; T += HEATK * d; q = HEATK * d / h;
        S += (1.f - S) * (1.f - __expf(-P[P_SOOTF] * F * smooth(0.3f, 0.6f, T) * h));   // soot grows in hot fuel
    }
    const float hot = smooth(0.3f, 0.6f, T);
    S *= __expf(-(P[P_SOOTO] * O * hot + 3.f * (1.f - smooth(P[P_SMKT] - 0.15f, P[P_SMKT] + 0.15f, T))) * h);   // and burns out in hot air
    const float T2 = T * T;
    T -= h * (P[P_C4] * T2 * T2 * (1.f + P[P_CS] * S) + P[P_C1] * T);
    {                                                             // room air from in front of and behind the slice
        // mixes in: it brings its oxygen, and its cold.  Not evenly: a fire is many tongues with air between
        // them, and a slice through it meets tongue, then air, then tongue.  Taken evenly, the slice's flame is
        // one slab of fuel-rich gas that burns only round its rim, and whatever colours it is drawn in it shows
        // as a block (owner, 21 Dec: "fire never has blocks of colour").  So the air comes in as fingers, narrow
        // and tall, carried up with the gas: between them the gas stays a tongue, and burns along both sides.
        // Clear of the wood only: at its foot a flame is whole.
        float rate = P[P_O3];
        if (P[P_FING] > 0.f) {
            const float xm = (x + 0.5f) * (DOMW / GW), ym = (y + 0.5f) * (DOMW / GW), t = P[P_TIME];
            const unsigned sd = (unsigned)P[P_SEED] + 201u + 17u * l;
            const float n = 0.62f * vnoise(xm * P[P_FINGX] + 3.7f * l, (ym + P[P_FINGU] * t) * (0.22f * P[P_FINGX]), sd)
                          + 0.38f * vnoise(xm * 2.1f * P[P_FINGX] + 9.1f * l,
                                           (ym + 1.35f * P[P_FINGU] * t) * (0.5f * P[P_FINGX]), sd + 6u);
            const float f = smooth(0.54f, 0.62f, n) * smooth(6.f, 34.f, geo[i].y);
            rate *= 1.f + P[P_FING] * f;
        }
        // Between two sheets of the same fire there is not room air but more fire: of the even part of this
        // mixing, a share is with the sheets either side (their heat lights this one's gas, so the fire burns
        // as a body); the fingers are still room air.  An outer sheet's far side is the room.
        const float xz = P[P_XZ], base = P[P_O3];
        if (xz > 0.f) {
            float4 nb = make_float4(0.f, 1.f, 0.f, 0.f);          // room air
            float4 n0 = nb, n1 = nb;
            if (l > 0 && geo[i - GH * GW].y >= 0.f) n0 = sa[i - GH * GW];
            if (l < NL - 1 && geo[i + GH * GW].y >= 0.f) n1 = sa[i + GH * GW];
            const float mn = 1.f - __expf(-base * xz * P[P_XDZ] * h);
            F += (0.5f * (n0.x + n1.x) - F) * mn; O += (0.5f * (n0.y + n1.y) - O) * mn;
            T += (0.5f * (n0.z + n1.z) - T) * mn; S += (0.5f * (n0.w + n1.w) - S) * mn;
            rate -= base * xz;
            {   // what is left is room air: it comes as fast as the fire is thin here, front to back (lf_depth)
                const float fx = fminf(fmaxf((x + 0.5f) * ((float)DMW / GW) - 0.5f, 0.f), DMW - 1.001f),
                            fy = fminf(fmaxf((y + 0.5f) * ((float)DMH / GH) - 0.5f, 0.f), DMH - 1.001f);
                const int i0 = (int)fx, j0 = (int)fy;
                const float tx = fx - i0, ty = fy - j0;
                const float* m = P + P_DMAP + j0 * DMW + i0;
                rate *= (1.f - ty) * ((1.f - tx) * m[0] + tx * m[1]) + ty * ((1.f - tx) * m[DMW] + tx * m[DMW + 1]);
            }
        }
        const float m = 1.f - __expf(-rate * h);
        O += (1.f - O) * m; T -= T * m; F -= F * m; S -= S * m;
    }
    so[i] = make_float4(fminf(fmaxf(F, 0.f), 1.f), fminf(fmaxf(O, 0.f), 1.f), fminf(fmaxf(T, 0.f), 1.2f),
                        fminf(fmaxf(S, 0.f), 1.f));
    qo[i] = make_float2(q, vol);
}
extern "C" __global__
void lf_scb_r(const h4* __restrict__ sa_, const h4* __restrict__ sb_, h4* __restrict__ so_,
            float2* __restrict__ qo, const float2* __restrict__ vel, const float2* __restrict__ geo,
            const float* __restrict__ P, const float4* __restrict__ gsm)
{
    const HR sa{sa_}, sb{sb_}; const HW so{so_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= GW || yy >= GH * NL) return;
    const int l = yy / GH, y = yy - l * GH, i = yy * GW + x;
    const float h = P[P_H];
    {   // Most of a sheet is still room air, far from wood and flame: nothing happens there but the last trace of
        // warmth leaving.  Those cells take this short way (a fifth of the reads, none of the chemistry).
        const float4 r0 = sb[i]; const float2 g0 = geo[i];
        if (r0.x < 1e-3f && r0.z < 0.02f && r0.w < 1e-3f && g0.x <= 0.f && g0.y > 20.f && y < GH - 24) {
            const float4 a = sld(sb, l, x - 1, y), b = sld(sb, l, x + 1, y), c = sld(sb, l, x, y - 1),
                         d = sld(sb, l, x, y + 1);
            float mf = fmaxf(fmaxf(a.x, b.x), fmaxf(c.x, d.x)), mt = fmaxf(fmaxf(a.z, b.z), fmaxf(c.z, d.z));
            if (P[P_XZ] > 0.f) {
                if (l > 0) { const float4 n = sa[i - GH * GW]; mf = fmaxf(mf, fmaxf(n.x, n.w)); mt = fmaxf(mt, n.z); }
                if (l < NL - 1) { const float4 n = sa[i + GH * GW]; mf = fmaxf(mf, fmaxf(n.x, n.w)); mt = fmaxf(mt, n.z); }
            }
            if (mf < 1e-3f && mt < 0.02f) {
                const float k = __expf(-P[P_O3] * h);
                so[i] = make_float4(r0.x * k, fminf(1.f - (1.f - r0.y) * k, 1.f), r0.z * k, r0.w * k);
                qo[i] = make_float2(0.f, 0.f);
                return;
            }
        }
    }
    const float2 u = svel(vel, l, x, y, P);
    const float cx = x + 0.5f, cy = y + 0.5f;
    const float bx = cx - h * u.x, by = cy - h * u.y;
    float4 r = sb[i];
    if (bx >= 0.5f && bx <= GW - 0.5f && by >= 0.5f) {
        const float4 bar = sbil(sb, l, cx + h * u.x, cy + h * u.y), phi = sa[i];
        // the correction only where the gas moves a few cells a step: at speed it leaves chevrons
        const float cfl = h * sqrtf(u.x * u.x + u.y * u.y);
        const float km = 0.5f * fminf(P[P_MACK] / fmaxf(cfl, 1e-3f), 1.f);
        r.x += km * (phi.x - bar.x); r.y += km * (phi.y - bar.y);
        r.z += km * (phi.z - bar.z); r.w += km * (phi.w - bar.w);
        const int x0 = (int)floorf(bx - 0.5f), y0 = (int)floorf(by - 0.5f);
        const float4 a = sld(sa, l, x0, y0), b = sld(sa, l, x0 + 1, y0), c = sld(sa, l, x0, y0 + 1),
                     d = sld(sa, l, x0 + 1, y0 + 1);
        r.x = fminf(fmaxf(r.x, fminf(fminf(a.x, b.x), fminf(c.x, d.x))), fmaxf(fmaxf(a.x, b.x), fmaxf(c.x, d.x)));
        r.y = fminf(fmaxf(r.y, fminf(fminf(a.y, b.y), fminf(c.y, d.y))), fmaxf(fmaxf(a.y, b.y), fmaxf(c.y, d.y)));
        r.z = fminf(fmaxf(r.z, fminf(fminf(a.z, b.z), fminf(c.z, d.z))), fmaxf(fmaxf(a.z, b.z), fmaxf(c.z, d.z)));
        r.w = fminf(fmaxf(r.w, fminf(fminf(a.w, b.w), fminf(c.w, d.w))), fmaxf(fmaxf(a.w, b.w), fmaxf(c.w, d.w)));
    }
    if (P[P_DIFF] > 0.f) {
        // Heat and the gases diffuse, ~20 x faster at flame heat than in room air.  It is what ends a flame: a
        // thread of fuel a few mm thick meets its air and is gone in hundredths of a second, a thick pocket lasts
        // long enough to come away.  (Soot is particles: it does not.)
        const float4 c0 = sb[i], a = sld(sb, l, x - 1, y), b = sld(sb, l, x + 1, y), c = sld(sb, l, x, y - 1),
                     d = sld(sb, l, x, y + 1);
        const float Ta = 1.f + 4.67f * fmaxf(c0.z, 0.f);
        const float nref = P[P_NREF];
        if (nref <= 1.01f) {
        const float kd = fminf(P[P_DIFF] * Ta * sqrtf(Ta), 0.22f);
        r.x += kd * (a.x + b.x + c.x + d.x - 4.f * c0.x);
        r.y += kd * (a.y + b.y + c.y + d.y - 4.f * c0.y);
        r.z += kd * (a.z + b.z + c.z + d.z - 4.f * c0.z);
        } else {
            // Fewer steps than the reference rate (lf_conf has the reasoning).  The diffusion: its number a
            // reference step, clamped as it is there, nref times.  The trace-back's own smoothing: 1/12 a step
            // each way, less what the MacCormack correction takes back (2 km of it), at the reference rate's
            // steps against this one's; soot too (it is carried, though it does not diffuse).  As two steps of
            // half each.
            const float kd1 = fminf(P[P_DIFF] / nref * Ta * sqrtf(Ta), 0.22f);
            const float cfl = fmaxf(h * sqrtf(u.x * u.x + u.y * u.y), 1e-3f);
            const float kmr = fminf(nref * P[P_MACK] / cfl, 1.f), kmn = fminf(P[P_MACK] / cfl, 1.f);
            const float ka = fmaxf(nref * (1.f - kmr) - (1.f - kmn), 0.f) * (1.f / 12.f);
            const float kg = fminf(0.5f * (nref * kd1 + ka), 0.24f), ks = fminf(0.5f * ka, 0.24f);
            const float4 e0 = sld(sb, l, x - 1, y - 1), e1 = sld(sb, l, x + 1, y - 1), e2 = sld(sb, l, x - 1, y + 1),
                         e3 = sld(sb, l, x + 1, y + 1), f0 = sld(sb, l, x - 2, y), f1 = sld(sb, l, x + 2, y),
                         f2 = sld(sb, l, x, y - 2), f3 = sld(sb, l, x, y + 2);
            #define LF_L1(m) (a.m + b.m + c.m + d.m - 4.f * c0.m)
            #define LF_L2(m) (f0.m + f1.m + f2.m + f3.m + 2.f * (e0.m + e1.m + e2.m + e3.m) - 8.f * (a.m + b.m + c.m + d.m) + 20.f * c0.m)
            r.x += 2.f * kg * LF_L1(x) + kg * kg * LF_L2(x);
            r.y += 2.f * kg * LF_L1(y) + kg * kg * LF_L2(y);
            r.z += 2.f * kg * LF_L1(z) + kg * kg * LF_L2(z);
            r.w += 2.f * ks * LF_L1(w) + ks * ks * LF_L2(w);
            #undef LF_L1
            #undef LF_L2
        }
    }
    float F = r.x, O = r.y, T = r.z, S = r.w;
    if (!(F == F && O == O && T == T && S == S)) { F = 0.f; O = 1.f; T = 0.f; S = 0.f; }
    const float2 g = geo[i];
    if (g.y < -1.f) { F = 0.f; S = 0.f; T *= 0.5f; }             // inside the wood
    float vol = 0.f;
    // Sources are met along the gas's path this step, not only where it lands.  Gas leaves the wood at several
    // cells a step: with the source read only at the landing cell, gas that crossed the seeping band between two
    // steps got nothing, and the flame above came out in rungs one step's travel apart.
    const float px = cx - bx, py = cy - by;
    const float plen = sqrtf(px * px + py * py);
    // (a path twice as long below the reference rate: as many places along it again)
    const int ns = P[P_PATH] > 0.5f ? min(P[P_NREF] > 1.01f ? 16 : 8, 1 + (int)(plen * (1.f / 1.5f))) : 1;
    float acc = 0.f;
    for (int k = 0; k < ns; ++k) {
        const float f = ns > 1 ? (k + 0.5f) / ns : 1.f;
        const float sx = bx + f * px, sy = by + f * py;
        const float gk = ns > 1 ? gsrc(geo, l, sx, sy) : g.x;
        if (gk > 0.004f) acc += gk;                               // (geo.x is what that patch of wood gives off)
    }
    const float4 gm = gsm[i];
    if (acc > 0.f) {                                              // the wood's surface, giving off its gas
        const float inj = 1.f - __expf(-(P[P_FUEL] + P[P_PUFF]) * acc * (1.f / ns) * h);
        const float Tj = fminf(gm.z, 0.5f);                       // ... at the wood's own heat: cool wood smokes unlit
        F += (1.f - F) * inj; O *= 1.f - inj; T += fmaxf(Tj - T, 0.f) * inj;
    }
    if (g.x > 0.004f) vol = (P[P_VOL] + 0.6f * P[P_PUFF]) * g.x;  // the gas pushes out of the wood
    const float glw = gm.w * g.x / P[P_FCOG];                     // the char burning here (lf_src)
    if (glw > 0.003f) {                                           // glowing char warms the air on it, and uses it
        const float k = 1.f - __expf(-40.f * glw * h);
        T += fmaxf(gm.z - T, 0.f) * k; O -= 0.4f * O * k;
    }
    const int nj = (int)P[P_NJ];
    for (int j = 0; j < nj; ++j) {
        const float* J = P + P_JET + 8 * j;
        if ((int)J[0] != l) continue;
        const float dx = cx - J[1], dy = cy - J[2];
        const float w = (dx * dx + dy * dy) * J[3];
        const float reach = 3.f / sqrtf(J[3]) + plen;
        if (dx * dx + dy * dy < reach * reach) {
            float gj = 0.f;
            for (int k = 0; k < ns; ++k) {
                const float f = ns > 1 ? (k + 0.5f) / ns : 1.f;
                const float ex = bx + f * px - J[1], ey = by + f * py - J[2];
                gj += __expf(-fminf((ex * ex + ey * ey) * J[3], 30.f));
            }
            gj *= 1.f / ns;
            const float inj = 1.f - __expf(-J[6] * gj * h);
            F += (1.f - F) * inj; O *= 1.f - inj; T += fmaxf(J[7] - T, 0.f) * inj;
            if (w < 9.f) vol += 0.35f * J[6] * __expf(-w);
        }
    }
    float q = 0.f;
    if (T > T_IGN) {                                              // fuel burns where it meets air
        const float d = fminf(F, O * (1.f / S_ST)) * P[P_KB];
        F -= d; O -= d * S_ST; T += HEATK * d; q = HEATK * d / h;
        S += (1.f - S) * (1.f - __expf(-P[P_SOOTF] * F * smooth(0.3f, 0.6f, T) * h));   // soot grows in hot fuel
    }
    const float hot = smooth(0.3f, 0.6f, T);
    S *= __expf(-(P[P_SOOTO] * O * hot + 3.f * (1.f - smooth(P[P_SMKT] - 0.15f, P[P_SMKT] + 0.15f, T))) * h);   // and burns out in hot air
    if (P[P_NREF] <= 1.01f) {
    const float T2 = T * T;
    T -= h * (P[P_C4] * T2 * T2 * (1.f + P[P_CS] * S) + P[P_C1] * T);
    } else {                                                      // (the cooling is steep in T: in reference steps)
        const int nc = (int)(P[P_NREF] + 0.99f);
        for (int k = 0; k < nc; ++k) {
            const float T2 = T * T;
            T -= (h / nc) * (P[P_C4] * T2 * T2 * (1.f + P[P_CS] * S) + P[P_C1] * T);
        }
    }
    {                                                             // room air from in front of and behind the slice
        // mixes in: it brings its oxygen, and its cold.  Not evenly: a fire is many tongues with air between
        // them, and a slice through it meets tongue, then air, then tongue.  Taken evenly, the slice's flame is
        // one slab of fuel-rich gas that burns only round its rim, and whatever colours it is drawn in it shows
        // as a block (owner, 21 Dec: "fire never has blocks of colour").  So the air comes in as fingers, narrow
        // and tall, carried up with the gas: between them the gas stays a tongue, and burns along both sides.
        // Clear of the wood only: at its foot a flame is whole.
        float rate = P[P_O3];
        if (P[P_FING] > 0.f) {
            const float xm = (x + 0.5f) * (DOMW / GW), ym = (y + 0.5f) * (DOMW / GW), t = P[P_TIME];
            const unsigned sd = (unsigned)P[P_SEED] + 201u + 17u * l;
            const float n = 0.62f * vnoise(xm * P[P_FINGX] + 3.7f * l, (ym + P[P_FINGU] * t) * (0.22f * P[P_FINGX]), sd)
                          + 0.38f * vnoise(xm * 2.1f * P[P_FINGX] + 9.1f * l,
                                           (ym + 1.35f * P[P_FINGU] * t) * (0.5f * P[P_FINGX]), sd + 6u);
            const float f = smooth(0.54f, 0.62f, n) * smooth(6.f, 34.f, geo[i].y);
            rate *= 1.f + P[P_FING] * f;
        }
        // Between two sheets of the same fire there is not room air but more fire: of the even part of this
        // mixing, a share is with the sheets either side (their heat lights this one's gas, so the fire burns
        // as a body); the fingers are still room air.  An outer sheet's far side is the room.
        const float xz = P[P_XZ], base = P[P_O3];
        if (xz > 0.f) {
            float4 nb = make_float4(0.f, 1.f, 0.f, 0.f);          // room air
            float4 n0 = nb, n1 = nb;
            if (l > 0 && geo[i - GH * GW].y >= 0.f) n0 = sa[i - GH * GW];
            if (l < NL - 1 && geo[i + GH * GW].y >= 0.f) n1 = sa[i + GH * GW];
            const float mn = 1.f - __expf(-base * xz * P[P_XDZ] * h);
            F += (0.5f * (n0.x + n1.x) - F) * mn; O += (0.5f * (n0.y + n1.y) - O) * mn;
            T += (0.5f * (n0.z + n1.z) - T) * mn; S += (0.5f * (n0.w + n1.w) - S) * mn;
            rate -= base * xz;
            {   // what is left is room air: it comes as fast as the fire is thin here, front to back (lf_depth)
                const float fx = fminf(fmaxf((x + 0.5f) * ((float)DMW / GW) - 0.5f, 0.f), DMW - 1.001f),
                            fy = fminf(fmaxf((y + 0.5f) * ((float)DMH / GH) - 0.5f, 0.f), DMH - 1.001f);
                const int i0 = (int)fx, j0 = (int)fy;
                const float tx = fx - i0, ty = fy - j0;
                const float* m = P + P_DMAP + j0 * DMW + i0;
                rate *= (1.f - ty) * ((1.f - tx) * m[0] + tx * m[1]) + ty * ((1.f - tx) * m[DMW] + tx * m[DMW + 1]);
            }
        }
        const float m = 1.f - __expf(-rate * h);
        O += (1.f - O) * m; T -= T * m; F -= F * m; S -= S * m;
    }
    so[i] = make_float4(fminf(fmaxf(F, 0.f), 1.f), fminf(fmaxf(O, 0.f), 1.f), fminf(fmaxf(T, 0.f), 1.2f),
                        fminf(fmaxf(S, 0.f), 1.f));
    qo[i] = make_float2(q, vol);
}

// ------------------------------------------------------------------ smoke (per slice, on the velocity grid)
// x = dark (soot that left the flame), y = pale (tar droplets, steam).  It is kept on the coarser grid: smoke is
// soft, and a cell of 4 mm lets it spread at the rate real smoke does (a finer one keeps it as marbled threads).
// Beyond the open top and sides: clean air.
__device__ __forceinline__ float2 mld(const float2* m, int l, int x, int y) {
    if (x < 0 || x >= VW || y < 0) return make_float2(0.f, 0.f);
    return m[(l * VH + min(y, VH - 1)) * VW + x];
}
// the drawn copy (scalar grid) at continuous cell coords
__device__ __forceinline__ float2 mbil(const float2* m, int l, float fx, float fy) {
    if (fx < 0.f || fx > (float)GW || fy < 0.f || fy > (float)GH) return make_float2(0.f, 0.f);
    fx = fminf(fmaxf(fx - 0.5f, 0.f), GW - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), GH - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0;
    const float2* p = m + (l * GH + y0) * GW + x0;
    const float2 a = p[0], b = p[1], c = p[GW], d = p[GW + 1];
    return make_float2((1.f - ty) * ((1.f - tx) * a.x + tx * b.x) + ty * ((1.f - tx) * c.x + tx * d.x),
                       (1.f - ty) * ((1.f - tx) * a.y + tx * b.y) + ty * ((1.f - tx) * c.y + tx * d.y));
}
__device__ __forceinline__ void bsw(float t, float* w) {         // cubic B-spline weights
    const float t2 = t * t, t3 = t2 * t;
    w[0] = (1.f - t) * (1.f - t) * (1.f - t) * (1.f / 6.f); w[3] = t3 * (1.f / 6.f);
    w[1] = (3.f * t3 - 6.f * t2 + 4.f) * (1.f / 6.f); w[2] = 1.f - w[0] - w[1] - w[3];
}
__device__ __forceinline__ void crw(float t, float* w) {         // Catmull-Rom weights
    const float t2 = t * t, t3 = t2 * t;
    w[0] = -0.5f * t3 + t2 - 0.5f * t; w[1] = 1.5f * t3 - 2.5f * t2 + 1.f;
    w[2] = -1.5f * t3 + 2.f * t2 + 0.5f * t; w[3] = 0.5f * t3 - 0.5f * t2;
}
// HOOK (surface smoke): what wood that is heating but not burning cleanly gives off at scalar cell i, per second
// (x SMKSURF), from the fuel model's map (`gsm`, beside `geo`; lf_src writes it): x, the gas the wood gives off
// where nothing over it is alight, y, steam (lf_smoke calls it for the four scalar cells under each of its own).
__device__ __forceinline__ float surf_smoke(const float4* __restrict__ gsm, int i, float T) {
    const float4 g = gsm[i];                 // x: gas the wood gives off where nothing is alight; y: steam
    return g.x * (1.f - smooth(0.20f, 0.50f, T)) + g.y;
}
// One step: carried by the gas, made where flame goes out, thinned, drawn off.
extern "C" __global__
void lf_smoke(const float2* __restrict__ ma, float2* __restrict__ mo, const h4* __restrict__ sc_,
              const float2* __restrict__ vel, const float2* __restrict__ geo, const float* __restrict__ P,
              const float4* __restrict__ gsm, const float* __restrict__ wa, float* __restrict__ wo)
{
    const HR sc{sc_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float h = P[P_HSM];
    const float cx = x + 0.5f, cy = y + 0.5f;
    const int si = (l * GH + 2 * y) * GW + 2 * x;                // the four scalar cells under this one
    const float4 s0 = sc[si], s1 = sc[si + 1], s2 = sc[si + GW], s3 = sc[si + GW + 1];
    const float F = 0.25f * (s0.x + s1.x + s2.x + s3.x), O = 0.25f * (s0.y + s1.y + s2.y + s3.y),
                T = 0.25f * (s0.z + s1.z + s2.z + s3.z);
    if (geo[si].y < -1.f && geo[si + GW + 1].y < -1.f) { mo[i] = make_float2(0.f, 0.f); wo[i] = 0.f; return; }   // inside the wood
    const float2 v = vel[i];
    float2 vm = v;
    if (P[P_RK2] > 0.5f) vm = vbil(vel, l, cx - 0.5f * h * v.x, cy - 0.5f * h * v.y);
    // The flue draws the air over the hearth upward, all across the opening: the slice's own flow has only the
    // plume and what it pulls in, so without this smoke that leaves the plume hangs beside the fire.
    vm.y -= P[P_SMKFLUE] * smooth(0.f, 0.25f * VW, VH - cy);
    const float fx = cx - h * vm.x - 0.5f, fy = cy - h * vm.y - 0.5f;
    const float x0f = floorf(fx), y0f = floorf(fy);
    const int x0 = (int)x0f, y0 = (int)y0f;
    float wx[4], wy[4], bx[4], by[4];
    // Catmull-Rom keeps a wisp's edge; the B-spline blurs (at full weight ~3e-4 m2/s: the spreading of cooled smoke)
    crw(fx - x0f, wx); crw(fy - y0f, wy); bsw(fx - x0f, bx); bsw(fy - y0f, by);
    float2 cr = make_float2(0.f, 0.f), bs = cr, lo = make_float2(1e9f, 1e9f), hi = make_float2(0.f, 0.f);
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            const float2 a = mld(ma, l, x0 - 1 + k, y0 - 1 + j);
            const float w = wx[k] * wy[j], b = bx[k] * by[j];
            cr.x += w * a.x; cr.y += w * a.y; bs.x += b * a.x; bs.y += b * a.y;
            if (j >= 1 && j <= 2 && k >= 1 && k <= 2) {
                lo.x = fminf(lo.x, a.x); lo.y = fminf(lo.y, a.y); hi.x = fmaxf(hi.x, a.x); hi.y = fmaxf(hi.y, a.y);
            }
        }
    }
    cr.x = fminf(fmaxf(cr.x, lo.x), hi.x); cr.y = fminf(fmaxf(cr.y, lo.y), hi.y);
    // The plume's warmth: the heat this sheet's gas gives to room air from the third dimension is not gone, it is
    // in that air, which rises with the column.  Carried as the smoke is; fed at the rate the gas loses it; thinning
    // as the column widens front to back (in the sheet's own plane the gas's motion spreads it).  0 where PLUME is.
    float W = 0.f;
    if (P[P_PLUME] > 0.f) {
        if (fx > -1.f && fx < VW && fy > -1.f) {
            const float ax = fminf(fmaxf(fx, 0.f), VW - 1.001f), ay = fminf(fmaxf(fy, 0.f), VH - 1.001f);
            const int ix = (int)ax, iy = (int)ay;
            const float tx = ax - ix, ty = ay - iy;
            const float* q = wa + (l * VH + iy) * VW + ix;
            W = (1.f - ty) * ((1.f - tx) * q[0] + tx * q[1]) + ty * ((1.f - tx) * q[VW] + tx * q[VW + 1]);
        }
        W = fminf((W + P[P_PLUME] * T * h) * __expf(-P[P_PLUMEK] * h), 1.f);
        if (!(W == W)) W = 0.f;
    }
    wo[i] = W;
    const float warm = smooth(0.04f, 0.30f, T + 8.f * W);        // in the plume it is carried whole; cooled, it spreads
    const float be = fminf(P[P_SMKSPREAD] * (1.f - 0.7f * warm), 1.f);
    float dark = cr.x + be * (bs.x - cr.x), pale = cr.y + be * (bs.y - cr.y);
    if (!(dark == dark && pale == pale)) { dark = 0.f; pale = 0.f; }
    // made: soot that is carried below the extinction temperature goes out (the rate lf_scb takes it at) ...
    const float lo_t = P[P_SMKT] - 0.15f, hi_t = P[P_SMKT] + 0.15f;
    // (heavy soot breaks through as smoke; the thin soot along a flame's flank had all but burnt out - so as the
    // square: smoke comes off the sooty tips and where a flame is smothered, not from all round its outline)
    const float gone = 0.25f * (s0.w * s0.w * (1.f - smooth(lo_t, hi_t, s0.z)) + s1.w * s1.w * (1.f - smooth(lo_t, hi_t, s1.z))
                              + s2.w * s2.w * (1.f - smooth(lo_t, hi_t, s2.z)) + s3.w * s3.w * (1.f - smooth(lo_t, hi_t, s3.z)));
    dark += P[P_SMKSOOT] * gone * (1.f - __expf(-3.f * h));
    pale += 1.2f * P[P_SMKSOOT] * gone * (1.f - __expf(-3.f * h));   // (wood smoke off a tip is grey: the tar rides with the soot)
    // ... wood gas that cooled before it met air and heat condenses to a pale smoke ...
    pale += P[P_SMKFUEL] * F * (1.f - smooth(T_IGN - 0.04f, T_IGN + 0.10f, T)) * h;
    // ... and what the wood itself gives off where it is not alight
    const float cs = 2.f * x + 1.f;
    pale += P[P_SMKSURF] * 0.25f * (surf_smoke(gsm, si, s0.z) + surf_smoke(gsm, si + 1, s1.z)
                                    + surf_smoke(gsm, si + GW, s2.z) + surf_smoke(gsm, si + GW + 1, s3.z)) * h;
    // unmade: back in flame the droplets boil off and burn, and soot burns in hot air as soot does
    pale *= __expf(-14.f * smooth(0.40f, 0.75f, T) * h);
    dark *= __expf(-0.25f * P[P_SOOTO] * O * smooth(0.3f, 0.6f, T) * h);
    // it thins as it spreads through the depth of the fire and the flue draws it (steam goes first); out of the
    // warm plume it is spreading into still air, and goes faster (indoors: the chimney's throat takes what leaves
    // the column; out of doors only the frame's edge does, so it thins slowly: SMKCOOLX)
    const float thin = P[P_SMKTHIN] * (1.f + P[P_SMKCOOLX] * (1.f - warm));
    // the open faces: nothing pools against the top or drifts out at the sides into the room
    const float es = fmaxf(fmaxf(1.f - cx * (1.f / (0.10f * VW)), 1.f - (VW - cx) * (1.f / (0.10f * VW))), 0.f);
    const float et = fmaxf(1.f - cy * (1.f / (0.07f * VH)), 0.f);
    const float off = 8.f * es + 10.f * et;
    dark *= __expf(-(thin + off) * h); pale *= __expf(-(1.6f * thin + off) * h);
    if (P[P_SMKSIDER] < 1.f) {
        // ... but with a wind only the side it blows from: downwind the smoke is carried out of the frame, as it
        // is (what the side took is given back, x SMKSIDER of it kept; written so, the still room's sum is as it was)
        const float el = fmaxf(1.f - cx * (1.f / (0.10f * VW)), 0.f), er = fmaxf(1.f - (VW - cx) * (1.f / (0.10f * VW)), 0.f);
        const float back = __expf(8.f * (es - fmaxf(el, P[P_SMKSIDER] * er)) * h);
        dark *= back; pale *= back;
    }
    mo[i] = make_float2(fminf(fmaxf(dark, 0.f), 6.f), fminf(fmaxf(pale, 0.f), 6.f));
}
// the drawn copy: twice as fine, through a cubic B-spline (no facets when the screen enlarges it again)
extern "C" __global__
void lf_smup(const float2* __restrict__ m, float2* __restrict__ mu, unsigned char* __restrict__ smk)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= GW || yy >= GH * NL) return;
    const int l = yy / GH, y = yy - l * GH;
    const float fx = (x + 0.5f) * 0.5f - 0.5f, fy = (y + 0.5f) * 0.5f - 0.5f;
    const float x0f = floorf(fx), y0f = floorf(fy);
    float wx[4], wy[4];
    bsw(fx - x0f, wx); bsw(fy - y0f, wy);
    float2 o = make_float2(0.f, 0.f);
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            const float2 a = mld(m, l, (int)x0f - 1 + k, (int)y0f - 1 + j);
            const float w = wx[k] * wy[j];
            o.x += w * a.x; o.y += w * a.y;
        }
    }
    mu[yy * GW + x] = o;
    const int any = __syncthreads_or(o.x + o.y > 1.9e-4f);         // (GW, GH are whole blocks: every thread is here)
    if (threadIdx.x == 0 && threadIdx.y == 0) smk[blockIdx.y * (GW >> 5) + blockIdx.x] = any != 0;
}

// the look's fixed numbers (tried against stills, 21 Dec)
#define LK_Z0 0.36f     /* a fissure glows where the log's heat passes this ... */
#define LK_Z1 0.50f     /* ... fully at this (0 = room, 1 = 1700 K) */
#define LK_Z2 0.60f     /* ... in patches; all of them where it passes this ... */
#define LK_Z3 0.75f     /* ... to this */
#define LK_ZT 0.07f     /* how much hotter its bottom shows than the faces by it */
#define LK_W0 0.30f     /* a fissure in thin char: this share of its full width ... */
#define LK_W1 0.30f     /* ... and the char (share of the log's radius) at which it is full */
#define LK_T0 0.50f     /* the bed's glow: a flank's dull red ... */
#define LK_T1 0.30f     /* ... to the yellow-white deep in a gap */
#define LK_H0 0.05f     /* the fire's heart: its half width, m ... */
#define LK_H1 0.24f     /* ... and where it has faded out */
#define LK_HB 1.0f      /* how much more blue there (1.5: "bit too much blue ... everywhere", owner 21 Dec) */
#define LK_HW 0.6f      /* how much of the heart's feet are blue outside the clean-gas patches (was all of them) */
#define LK_C0 0.7f      /* the soot round about (x 0.3) from which a flame counts as a body ... */
#define LK_C1 2.2f      /* ... to its deep middle */
#define LK_FC 0.9f      /* a flame's body: how much brighter its deep middle is than its thin rim ... */
#define LK_FT 0.40f     /* ... and how far its colour goes from the rim's towards the fresh gas's gold */
/* a flame is a shell: the unburnt gas inside it lacks P_HOLLOW of its glow (the Flame translucency setting) ... */
#define LK_HF0 0.04f    /* ... from this much fuel still in the gas ... */
#define LK_HF1 0.25f    /* ... to this, */
#define LK_HQ0 4.0f     /* less where it is burning right there: from this rate ... */
#define LK_HQ1 14.0f    /* ... to this (the shell itself) */
// ------------------------------------------------------------------ emission per slice (2 x the scalar grid)
extern "C" __global__
void lf_emit(const h4* __restrict__ sc_, const float2* __restrict__ q, h4* __restrict__ E,
             const float* __restrict__ L, const float* __restrict__ P, const float2* __restrict__ vel,
             const float2* __restrict__ geo, unsigned char* __restrict__ lit,
             const unsigned char* __restrict__ ezp, unsigned char* __restrict__ ezn, float* __restrict__ hacc)
{
    const HR sc{sc_};
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= EW || yy >= EH * NL) return;                        // (never: EW, EH are whole blocks of 32 x 8)
    // (the block's light, whole and as drawn: cleared here, before the barrier every thread passes)
    if (threadIdx.x == 0 && threadIdx.y == 0) {
        hacc[2 * (blockIdx.y * (EW >> 5) + blockIdx.x)] = 0.f; hacc[2 * (blockIdx.y * (EW >> 5) + blockIdx.x) + 1] = 0.f;
    }
    // (a byte a block of 32 x 8 texels: "something glows here".  Cleared here; lf_shut and lf_sparks set it)
    if (threadIdx.x == 0 && threadIdx.y == 0) lit[blockIdx.y * (EW >> 5) + blockIdx.x] = 0;
    const int l = yy / EH, y = yy - l * EH;
    // The 4 x 4 cells each texel filters are 20 x 8 for the whole block: read once, by 160 of its threads, and
    // filtered from there (each of the 256 read its own 16 before).  If every one of them is cold air (no heat at
    // all, next to no fuel, soot or burning), every texel of the block is exactly nought: written once, and left
    // alone for as long as that lasts (ezp: it was so a frame ago too; ezn: it is so now, for lf_shut).
    __shared__ float tl[5][160];
    const int tid = threadIdx.y * 32 + threadIdx.x, blk = blockIdx.y * (EW >> 5) + blockIdx.x;
    const int cx0 = (int)blockIdx.x * 16 - 2, cy0 = (((int)blockIdx.y * 8 - l * EH) >> 1) - 2;
    int cold = 1, dark = 1;
    if (tid < 160) {
        const int k = (l * GH + min(max(cy0 + tid / 20, 0), GH - 1)) * GW + min(max(cx0 + tid % 20, 0), GW - 1);
        const float4 a = sc[k];
        const float qk = q[k].x;
        tl[0][tid] = a.x; tl[1][tid] = a.y; tl[2][tid] = a.z; tl[3][tid] = a.w; tl[4][tid] = qk;
        cold = a.z == 0.f && a.w <= 0.019f && a.x <= 0.019f && qk <= 6.9f;
        dark = a.w <= 0.019f && a.x <= 0.0095f && qk <= 0.49f;
    }
    const int allcold = __syncthreads_and(cold), alldark = __syncthreads_and(dark);
    if (allcold) {
        if (ezp[blk] != 1) E[yy * EW + x] = pk4(make_float4(0.f, 0.f, 0.f, 0.f));
        if (tid == 0) ezn[blk] = 1;
        return;
    }
    // (ezn: 1 all nought; 2 no light in it, only the gas's warmth: every texel takes the early-out below, whatever
    // its own sixteen cells, so only the warmth is filtered; 0 anything else)
    if (tid == 0) ezn[blk] = alldark ? 2 : 0;
    const float fx = (x + 0.5f) * 0.5f - 0.5f, fy = (y + 0.5f) * 0.5f - 0.5f;
    const float x0f = floorf(fx), y0f = floorf(fy);
    const int x0 = (int)x0f, y0 = (int)y0f;
    const float tx = fx - x0f, ty = fy - y0f;
    float wx[4], wy[4];                                          // cubic B-spline: no facets under the steep ramp
    wx[0] = (1.f - tx) * (1.f - tx) * (1.f - tx) * (1.f / 6.f); wx[3] = tx * tx * tx * (1.f / 6.f);
    wx[1] = (3.f * tx * tx * tx - 6.f * tx * tx + 4.f) * (1.f / 6.f); wx[2] = 1.f - wx[0] - wx[1] - wx[3];
    wy[0] = (1.f - ty) * (1.f - ty) * (1.f - ty) * (1.f / 6.f); wy[3] = ty * ty * ty * (1.f / 6.f);
    wy[1] = (3.f * ty * ty * ty - 6.f * ty * ty + 4.f) * (1.f / 6.f); wy[2] = 1.f - wy[0] - wy[1] - wy[3];
    if (alldark) {
        float Td = 0.f;
        #pragma unroll
        for (int j = 0; j < 4; ++j) {
            #pragma unroll
            for (int i = 0; i < 4; ++i) Td += wx[i] * wy[j] * tl[2][(y0 - 1 + j - cy0) * 20 + x0 - 1 + i - cx0];
        }
        E[yy * EW + x] = pk4(make_float4(0.f, 0.f, 0.f, Td)); return;
    }
    float F = 0.f, O = 0.f, T = 0.f, S = 0.f, Q = 0.f;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        #pragma unroll
        for (int i = 0; i < 4; ++i) {
            const int k = (y0 - 1 + j - cy0) * 20 + x0 - 1 + i - cx0;      // (the cell, edge-clamped, as read above)
            const float w = wx[i] * wy[j];
            F += w * tl[0][k]; O += w * tl[1][k]; T += w * tl[2][k]; S += w * tl[3][k]; Q += w * tl[4][k];
        }
    }
    // nothing here to glow (every term below is exactly nought): most of a sheet, most of the time
    // (... and warm gas that has no fuel, is not burning and has next to no soot: the plume over the flames.  With
    // F <= 0.01 and Q <= 0.5 nothing is "in the flame", so the glow, the sheet and the blue below are each nought.)
    if (S <= 0.02f && Q <= 7.f && F <= 0.02f && (T <= 0.3f || (F <= 0.01f && Q <= 0.5f))) {
        E[yy * EW + x] = pk4(make_float4(0.f, 0.f, 0.f, T)); return;
    }
    // A slice is not a projection: lit gas is seen through the burning sheet that wraps it, and the grid's own
    // temperature there is a smear of that sheet (the soot reads 1070-1350 K at every height).  The sheet's soot is
    // hottest where the gas is fresh off the wood and loses heat by its own glow as it climbs: gold low down, deep
    // orange and red at the tips and in pockets that have come away.  How fresh = how much fuel the gas still has.
    // ... or that it is burning right here: down a flame's sides the sheet is at the edge itself, hot and sharp.
    const float fresh = fmaxf(__powf(smooth(0.02f, P[P_YF], F), P[P_YSHAPE]), 0.8f * smooth(2.f, 12.f, Q));
    const float Tf = P[P_TTIP] + (P[P_THOT] - P[P_TTIP]) * fresh;
    const float in_flame = fmaxf(smooth(0.01f, 0.12f, F), smooth(0.5f, 3.f, Q)) * smooth(T_IGN, T_IGN + 0.12f, T);
    const float Tv = T + fmaxf(Tf - T, 0.f) * in_flame;
    // soot glows as a black body does once it is thick enough to hide what is behind it: no brighter than that.
    // Soot that has strayed out of the flame into the air is cooler than any tip, and goes dark as steeply as
    // physics has it (the nearly flat ramp is for the flame; without this the strays show as a red fringe).
    // How much soot the eye looks through.  A tongue of flame is as deep as it is wide, and the slice knows only
    // its width: so the soot round about (1 and 2 cm off) stands for the depth.  The middle of a broad tongue is
    // then bright and runs to gold, its rim and any thin wisp are a thinner orange (owner, 21 Dec: "too
    // homogenously orange ... a local contrast / gamut issue").
    float col = S, core = 0.f;
    if (P[P_DEPTH] > 0.f && S > 0.004f) {
        const h4* sl = sc_ + (size_t)l * GH * GW;
        float th = 0.f;
        #pragma unroll
        for (int k = 0; k < 5; ++k) {
            const float a = 1.2566371f * k, ca = cosf(a), sa = sinf(a);
            th += bil4(sl, fx + 0.5f + 5.f * ca, fy + 0.5f + 5.f * sa, GW, GH).w
                + bil4(sl, fx + 0.5f - 11.f * ca, fy + 0.5f - 11.f * sa, GW, GH).w
                + bil4(sl, fx + 0.5f + 20.f * sa, fy + 0.5f - 20.f * ca, GW, GH).w;
        }
        // (1, 2 and 4 cm off: the heart of a broad flame keeps getting deeper, so it never fills evenly)
        col = S * (1.f - P[P_DEPTH] + P[P_DEPTH] * th * (1.f / (15.f * 0.3f)));
        core = smooth(LK_C0, LK_C1, th * (1.f / (15.f * 0.3f)));    // how deep in a body this is (0 its rim, a wisp)
    }
    // ... and its sheet is not even: where the gas turns one way it is drawn thin, the other way it is gathered.
    // Streaks along the flow, moving with it.
    if (P[P_STREAK] > 0.f) {
        const float vx = (x + 0.5f) * 0.25f, vy = (y + 0.5f) * 0.25f;
        const float w = (vbil(vel, l, vx + 1.f, vy).y - vbil(vel, l, vx - 1.f, vy).y
                       - vbil(vel, l, vx, vy + 1.f).x + vbil(vel, l, vx, vy - 1.f).x) * 0.5f;       // curl, / s
        col *= 1.f + P[P_STREAK] * w / (fabsf(w) + 60.f);
    }
    // The glow against the soot looked through: steeper than in proportion, so a tongue is bright in its heart
    // and falls away fast to its rim, and its outline is where the soot begins, drawn sharp.
    const float3 c = lut(L, Tv + LK_FT * core * in_flame * fmaxf(P[P_THOT] - Tv, 0.f));
    const float pr = __powf(fmaxf(col, 0.f) * 2.f, P[P_CONTR]);
    float e = (1.f - __expf(-P[P_SOOTK] * pr)) * P[P_GAIN] * (1.f - 0.3f * LK_FC + LK_FC * core) * smooth(0.02f, 0.02f + P[P_RIM], S)
            * __expf(-P[P_EDGEK] * fmaxf(P[P_TTIP] - Tv, 0.f));
    // A flame is a shell (owner, 22 Dec, with a real fire lit: "the flames themselves are translucent, in their
    // central areas"): the gas inside has not met its air, and what is behind shows through it.  In the picture
    // only: the light it gives the wood and the room is the whole flame's (hacc: lf_chain).
    const float e_full = e;
    // (... by degrees: P_HSOFT widens the bands, so the inside darkens gradually and the edge is not a line)
    e *= 1.f - P[P_HOLLOW] * smooth(LK_HF0, LK_HF1 + 0.6f * P[P_HSOFT], F) * (1.f - smooth(LK_HQ0, LK_HQ1 + 40.f * P[P_HSOFT], Q));
    // The burning sheet itself, seen edge on, is the brightest thing in a flame: a fine bright line along each
    // tongue's side, with the thinner glow of the gas between.  Without it a tongue is an even fill, and reads as
    // paint (owner, 21 Dec: "the colour blocks look weirdly cartoony").
    const float sheet_e = P[P_SHEET] * smooth(7.f, 20.f, Q) * in_flame * smooth(0.f, 0.06f, S + F)
                        * smooth(3.f, 8.f, geo[(l * GH + min(max(y0, 0), GH - 1)) * GW + min(max(x0, 0), GW - 1)].y);
    // The burning's own blue.  Not along every flame's foot (owner, 21 Dec: "blue is tingeing everywhere"), and not
    // only at jets (the same day: "now not enough blue", with a frame of a real fire: soft blue-violet at some
    // flame feet, at the pile's airy ends and over the embers).  It shows where gas burns before it has made soot:
    // where it leaves the wood fast (the root of a jet), and at feet that have plenty of air, in patches (some
    // wood gives a cleaner gas than other: the char's, which the fuel model is to say; until then the patches
    // wander slowly).  Within a few centimetres of the wood: higher up the soot's glow drowns it.
    const float foot = 1.f - smooth(6.f, 30.f, geo[(l * GH + min(max(y0, 0), GH - 1)) * GW + min(max(x0, 0), GW - 1)].y);
    const float2 ug = vbil(vel, l, (x + 0.5f) * 0.25f, (y + 0.5f) * 0.25f);
    const float jet = smooth(P[P_BLUEV], 2.f * P[P_BLUEV], sqrtf(ug.x * ug.x + ug.y * ug.y) * (DOMW / VW));
    const float patch = smooth(0.52f, 0.68f, vnoise(fx * (DOMW / GW) * 13.f + 7.3f * l, 0.06f * P[P_TIME] + 3.1f * l,
                                                    (unsigned)P[P_SEED] + 61u)) * smooth(0.4f, 0.75f, O);
    const float sheet = fminf(Q, 14.f) * (1.f - S) * (1.f - S) * smooth(0.3f, 0.7f, O) * smooth(0.02f, 0.15f, F);
    const float soft = 4.f * in_flame * smooth(0.3f, 0.6f, T) * (1.f - smooth(0.f, 0.10f, S));
    // ... and in the fire's heart (owner, 21 Dec: "in a fire this hot, the centre would be blue not yellow"): there
    // the wood is hottest and gives its gas fastest, and the flames' feet are clear blue before the soot comes.
    const float heart = 1.f - smooth(LK_H0, LK_H1, fabsf(DOMX0 + (x + 0.5f) * (DOMW / EW)));
    const float b = P[P_BLUE] * foot * (sheet * fmaxf(jet, patch) + (1.f + LK_HB * heart) * soft * fmaxf(patch, LK_HW * heart));
    const float3 ch = lut(L, fmaxf(Tv, P[P_TTIP] + 0.75f * (P[P_THOT] - P[P_TTIP])));
    {
        const float lc = 0.2126f * c.x + 0.7152f * c.y + 0.0722f * c.z;
        const float lo = (0.2126f * ch.x + 0.7152f * ch.y + 0.0722f * ch.z) * sheet_e + 0.345f * b;
        // (one texel in sixteen: the ratio of the two sums is all that is wanted, and 256 threads adding to one
        // pair of numbers queued behind each other: +0.7 ms a frame on the 4060)
        if ((threadIdx.x & 7) == 0 && (threadIdx.y & 1) == 0 && lc * e_full + lo > 1e-5f) {
            atomicAdd(hacc + 2 * blk, lc * e_full + lo); atomicAdd(hacc + 2 * blk + 1, lc * e + lo);
        }
    }
    E[yy * EW + x] = pk4(make_float4(c.x * e + ch.x * sheet_e + 0.14f * b, c.y * e + ch.y * sheet_e + 0.34f * b,     // (a deeper blue: 0.20, 0.42 read lilac)
                                 c.z * e + ch.z * sheet_e + b, T));
}

// The eye's persistence (owner, 21 Dec: it should look like real fire, not like filmed fire).  Flame gas moves
// 2-3 m/s, and the eye sums about a hundredth of a second: shown as frozen instants a frame apart it strobes.  So
// each point of the picture is the mean of what passed it in that time: taps back along the gas's own velocity
// (jittered per pixel and frame, so few taps give grain, not ghosts).  A film camera's 1/50 s would be twice as
// much: that is footage's smear, and not wanted.  The temperature (w, for the heat haze) is not smeared.
extern "C" __global__
void lf_shut(const h4* __restrict__ E, h4* __restrict__ Eo, const float2* __restrict__ vel,
             const float* __restrict__ P, unsigned char* __restrict__ lit, const unsigned char* __restrict__ ez,
             const unsigned char* __restrict__ xzp, unsigned char* __restrict__ xzn, const unsigned char* __restrict__ nearl)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= EW || yy >= EH * NL) return;
    {   // (a block lf_emit found all nought: nought here too, written once and then left; xz: this buffer's blocks)
        const int blk = blockIdx.y * (EW >> 5) + blockIdx.x;
        const bool t0 = threadIdx.x == 0 && threadIdx.y == 0;
        if (ez[blk] == 1) {
            if (!xzp[blk]) Eo[yy * EW + x] = pk4(make_float4(0.f, 0.f, 0.f, 0.f));
            if (t0) xzn[blk] = 1;
            return;
        }
        if (t0) xzn[blk] = 0;
        // (no light in this block nor in any that the gas at its fastest could bring here in the time the eye
        // sums: slow or fast, cold or warm, each texel comes out as it went in)
        if (!nearl[blk]) { Eo[yy * EW + x] = E[yy * EW + x]; return; }
    }
    const int l = yy / EH, y = yy - l * EH;
    const float4 c = ld4(E[yy * EW + x]);
    const float2 v = vbil(vel, l, (x + 0.5f) * 0.25f, (y + 0.5f) * 0.25f);
    const float dx = v.x * 4.f * P[P_SHUT], dy = v.y * 4.f * P[P_SHUT];           // emission px travelled, shutter open
    const float len = sqrtf(dx * dx + dy * dy);
    if (len < 1.5f || (c.w < 0.03f && c.x + c.y + c.z <= 0.f)) {                                       // slow, or cold dark air
        if (c.x != 0.f || c.y != 0.f || c.z != 0.f) lit[blockIdx.y * (EW >> 5) + blockIdx.x] = 1;
        Eo[yy * EW + x] = pk4(c); return;
    }
    const int n = min(12, 2 + (int)(len * 0.34f));
    const float j = hash1((unsigned)x, (unsigned)yy, (unsigned)P[P_FRAME]);
    const h4* El = E + (size_t)l * EH * EW;
    float r = 0.f, g = 0.f, b = 0.f;
    for (int k = 0; k < n; ++k) {
        const float f = (k + j) / n - 0.5f;
        const float4 a = bil4(El, x + 0.5f - f * dx, y + 0.5f - f * dy, EW, EH);
        r += a.x; g += a.y; b += a.z;
    }
    const float q = 1.f / n;
    if (r != 0.f || g != 0.f || b != 0.f) lit[blockIdx.y * (EW >> 5) + blockIdx.x] = 1;
    Eo[yy * EW + x] = pk4(make_float4(r * q, g * q, b * q, c.w));
}

// lf_shut's blocks with light within reach: one that may hold light (lf_emit's 0) within rx, ry blocks
extern "C" __global__
void lf_near(const unsigned char* __restrict__ ez, unsigned char* __restrict__ nearl, const int W, const int H,
             const int rx, const int ry)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    int any = 0;
    for (int j = max(y - ry, 0); j <= min(y + ry, H - 1); ++j)
        for (int i = max(x - rx, 0); i <= min(x + rx, W - 1); ++i) any |= ez[j * W + i] == 0;
    nearl[y * W + x] = any;
}

// ... spread by one block each way the bilinear reaches (a read at texel x0, y0 also takes x0 + 1, y0 + 1).  Any
// such map of W x H blocks; inv: the map says "nought here", and what is wanted is "something here or next door".
extern "C" __global__
void lf_dil(const unsigned char* __restrict__ lit, unsigned char* __restrict__ dil, const int W, const int H, const int inv)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const int x1 = min(x + 1, W - 1), y1 = min(y + 1, H - 1);
    const unsigned char a = lit[y * W + x], b = lit[y * W + x1], c = lit[y1 * W + x], d = lit[y1 * W + x1];
    dil[y * W + x] = inv ? !(a && b && c && d) : (a || b || c || d);
}

// sparks: carried by the gas, falling a little, cooling; drawn as the streak they covered this frame
extern "C" __global__
void lf_sparks(float* __restrict__ sp, const float2* __restrict__ vel, h4* __restrict__ E,
               const float* __restrict__ L, const float* __restrict__ P, const int n,
               const h4* __restrict__ sc_, const float2* __restrict__ geo, unsigned char* __restrict__ lit,
               unsigned char* __restrict__ xzn)
{
    const HR sc{sc_};
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float* s = sp + 8 * i;                 // x, y (scalar cells), vx, vy (/ s), age, life, slice, heat
    const float dt = P[P_DT];
    for (int c = 0; c < 4; ++c) {
        const float* w = P + P_SPAWN + 8 * c;        // slice, x, y, first, count, speed, lift, seed
        const int cnt = (int)w[4];
        if (cnt <= 0) continue;
        if (((i - (int)w[3]) % n + n) % n < cnt) {
            const unsigned sd = (unsigned)w[7] + 977u * i;
            const float a = 6.2831853f * hash1(sd, 1u), v0 = w[5] * (0.3f + 0.9f * hash1(sd, 2u));
            s[0] = w[1] + 4.f * (hash1(sd, 3u) - 0.5f); s[1] = w[2] + 4.f * (hash1(sd, 4u) - 0.5f);
            s[2] = cosf(a) * v0; s[3] = sinf(a) * v0 - w[6] * (0.4f + hash1(sd, 5u));
            s[4] = 0.f; s[5] = 0.35f + 2.4f * hash1(sd, 6u) * hash1(sd, 7u); s[6] = w[0];
            s[7] = 0.82f + 0.2f * hash1(sd, 8u);
        }
    }
    if (!(s[4] < s[5]) && dt > 0.f && P[P_SPKR] > 0.f) {
        // The fire throws its own sparks, and more of them the harder it is working (owner, 21 Dec: "I'd expect
        // more particles / emissions during intense flickering").  A spark at rest tries one place a frame: if
        // that is burning wood, it may lift off, the likelier the faster the gas is leaving there (a surge
        // doubles the speed and quadruples the sparks).  No count comes back to the host.
        const unsigned sd = hash_u(i * 2654435761u + 40503u * (unsigned)P[P_FRAME] + (unsigned)P[P_SEED]);
        const int sl = min((int)(hash1(sd, 21u) * NL), NL - 1);
        const float cx = hash1(sd, 22u) * (GW - 2) + 1.f, cy = hash1(sd, 23u) * (GH - 2) + 1.f;
        const int ci = (sl * GH + (int)cy) * GW + (int)cx;
        const float w = geo[ci].x;
        if (w > 0.05f) {
            const float T = sc[ci].z;
            const float2 u = vbil(vel, sl, cx * 0.5f, cy * 0.5f);
            const float ms = sqrtf(u.x * u.x + u.y * u.y) * (DOMW / VW);          // m / s
            const float pr = P[P_SPKR] * dt * w * smooth(0.35f, 0.7f, T) * ms * ms;
            if (hash1(sd, 24u) < pr) {
                s[0] = cx; s[1] = cy;
                s[2] = 2.f * u.x + 260.f * (hash1(sd, 25u) - 0.5f); s[3] = 2.f * u.y - 180.f * hash1(sd, 26u);
                s[4] = 0.f; s[5] = 0.3f + 2.6f * hash1(sd, 27u) * hash1(sd, 28u); s[6] = (float)sl;
                s[7] = 0.84f + 0.2f * hash1(sd, 29u);
            }
        }
    }
    if (!(s[4] < s[5]) || dt <= 0.f) return;
    const int l = min(max((int)s[6], 0), NL - 1);
    const float2 u = vbil(vel, l, s[0] * 0.5f, s[1] * 0.5f);
    const float k = 1.f - __expf(-dt * 7.f);
    const unsigned sd = hash_u(i * 7919u + (unsigned)P[P_FRAME]);
    float vx = s[2] + (2.f * u.x - s[2]) * k + 900.f * (hash1(sd, 11u) - 0.5f) * dt;
    float vy = s[3] + (2.f * u.y - s[3]) * k + 900.f * (hash1(sd, 12u) - 0.5f) * dt + 1100.f * dt;
    const float x0 = s[0], y0 = s[1], x1 = x0 + vx * dt, y1 = y0 + vy * dt;
    s[0] = x1; s[1] = y1; s[2] = vx; s[3] = vy; s[4] += dt;
    if (y1 > GH - 2.f) s[4] = s[5];
    const float a = fminf(s[4] / s[5], 1.f);
    const float3 c = lut(L, s[7] * (1.f - 0.42f * a));
    const float g = P[P_SPKG] * (1.f - a) * fminf(s[4] * 30.f, 1.f);
    const float xs = x1 + 0.35f * (x0 - x1), ys = y1 + 0.35f * (y0 - y1);   // a third of the frame's travel
    const float len = 2.f * sqrtf((x1 - xs) * (x1 - xs) + (y1 - ys) * (y1 - ys));
    const int ns = min(28, (int)len + 1);
    const float wgt = g / ns;
    for (int m = 0; m < ns; ++m) {
        const float f = (m + 0.5f) / ns;
        const float ex = 2.f * (xs + (x1 - xs) * f) - 0.5f, ey = 2.f * (ys + (y1 - ys) * f) - 0.5f;
        const int px = (int)floorf(ex), py = (int)floorf(ey);
        if (px < 0 || px >= EW - 1 || py < 0 || py >= EH - 1) continue;
        const float tx = ex - px, ty = ey - py;
        h4* e = E + ((l * EH + py) * EW + px);
        lit[((l * EH + py) >> 3) * (EW >> 5) + (px >> 5)] = 1; lit[((l * EH + py) >> 3) * (EW >> 5) + ((px + 1) >> 5)] = 1;
        xzn[((l * EH + py) >> 3) * (EW >> 5) + (px >> 5)] = 0; xzn[((l * EH + py) >> 3) * (EW >> 5) + ((px + 1) >> 5)] = 0;
        xzn[((l * EH + py + 1) >> 3) * (EW >> 5) + (px >> 5)] = 0; xzn[((l * EH + py + 1) >> 3) * (EW >> 5) + ((px + 1) >> 5)] = 0;
        lit[((l * EH + py + 1) >> 3) * (EW >> 5) + (px >> 5)] = 1; lit[((l * EH + py + 1) >> 3) * (EW >> 5) + ((px + 1) >> 5)] = 1;
        const float w00 = wgt * (1.f - tx) * (1.f - ty), w10 = wgt * tx * (1.f - ty);
        const float w01 = wgt * (1.f - tx) * ty, w11 = wgt * tx * ty;
        hadd3(e, c, w00); hadd3(e + 1, c, w10);
        e += EW;
        hadd3(e, c, w01); hadd3(e + 1, c, w11);
    }
}

// The picture to the output at exactly twice its size: what a bilinear gives there (weights 9:3:3:1 over 16, the
// edge repeated, rounded to nearest), a thread a source pixel.
extern "C" __global__
void lf_up2(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= w || y >= h) return;
    const int xm = max(x - 1, 0), xp = min(x + 1, w - 1), ym = max(y - 1, 0), yp = min(y + 1, h - 1);
    int L[3][3], R[3][3];                                       // a row's left and right pixel, x 4, by channel
    const int rows[3] = {ym, y, yp};
    #pragma unroll
    for (int r = 0; r < 3; ++r) {
        const uchar4* s = src + rows[r] * w;
        const uchar4 a = s[xm], b = s[x], c = s[xp];
        L[r][0] = a.x + 3 * b.x; L[r][1] = a.y + 3 * b.y; L[r][2] = a.z + 3 * b.z;
        R[r][0] = 3 * b.x + c.x; R[r][1] = 3 * b.y + c.y; R[r][2] = 3 * b.z + c.z;
    }
    uchar4* o = dst + (size_t)(2 * y) * (2 * w) + 2 * x;
    o[0] = make_uchar4((L[0][0] + 3 * L[1][0] + 8) >> 4, (L[0][1] + 3 * L[1][1] + 8) >> 4, (L[0][2] + 3 * L[1][2] + 8) >> 4, 255);
    o[1] = make_uchar4((R[0][0] + 3 * R[1][0] + 8) >> 4, (R[0][1] + 3 * R[1][1] + 8) >> 4, (R[0][2] + 3 * R[1][2] + 8) >> 4, 255);
    o += 2 * w;
    o[0] = make_uchar4((3 * L[1][0] + L[2][0] + 8) >> 4, (3 * L[1][1] + L[2][1] + 8) >> 4, (3 * L[1][2] + L[2][2] + 8) >> 4, 255);
    o[1] = make_uchar4((3 * R[1][0] + R[2][0] + 8) >> 4, (3 * R[1][1] + R[2][1] + 8) >> 4, (3 * R[1][2] + R[2][2] + 8) >> 4, 255);
}

// The same, with what is built round the fire brought to the output's own pixels: det, the detail layer's gain a
// pixel (lf_gbuf_q made it; glut: the gain a byte stands for, less one).  The picture's alpha is how much of each
// pixel's light is the surround's own (lf_comp); it is scaled up with the colour and the gain is applied by it,
// so flames, embers and logs keep their own softness.  kd: how far the detail is in (it fades in).  Where either
// is nought this is lf_up2 to the bit.
extern "C" __global__
void lf_fin2(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h,
             const unsigned char* __restrict__ det, const float* __restrict__ glut, const float kd)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= w || y >= h) return;
    const int xm = max(x - 1, 0), xp = min(x + 1, w - 1), ym = max(y - 1, 0), yp = min(y + 1, h - 1);
    int L[3][4], R[3][4];                                       // a row's left and right pixel, x 4, by channel
    const int rows[3] = {ym, y, yp};
    #pragma unroll
    for (int r = 0; r < 3; ++r) {
        const uchar4* s = src + rows[r] * w;
        const uchar4 a = s[xm], b = s[x], c = s[xp];
        L[r][0] = a.x + 3 * b.x; L[r][1] = a.y + 3 * b.y; L[r][2] = a.z + 3 * b.z; L[r][3] = a.w + 3 * b.w;
        R[r][0] = 3 * b.x + c.x; R[r][1] = 3 * b.y + c.y; R[r][2] = 3 * b.z + c.z; R[r][3] = 3 * b.w + c.w;
    }
    const size_t W2 = 2 * (size_t)w, at = (size_t)(2 * y) * W2 + 2 * x;
    uchar4* o = dst + at;
    const unsigned char* d = det + at;
    const float ka = kd * (1.f / 4080.f);                       // (the alpha's sum is of 16 x 255)
    #define LF_FIN(O, D, P, Q, wp, wq) { \
        const float m = 0.0625f * (1.f + ka * (wp * P[3] + wq * Q[3]) * glut[D]); \
        O = make_uchar4((unsigned char)fminf(m * (wp * P[0] + wq * Q[0]) + 0.5f, 255.f), \
                        (unsigned char)fminf(m * (wp * P[1] + wq * Q[1]) + 0.5f, 255.f), \
                        (unsigned char)fminf(m * (wp * P[2] + wq * Q[2]) + 0.5f, 255.f), 255); }
    LF_FIN(o[0], d[0], L[0], L[1], 1, 3)
    LF_FIN(o[1], d[1], R[0], R[1], 1, 3)
    LF_FIN(o[W2], d[W2], L[1], L[2], 3, 1)
    LF_FIN(o[W2 + 1], d[W2 + 1], R[1], R[2], 3, 1)
    #undef LF_FIN
}
// ... and to an output of any other size (bilinear, as present's), a thread an output pixel
extern "C" __global__
void lf_fin(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h, const int W, const int H,
            const unsigned char* __restrict__ det, const float* __restrict__ glut, const float kd)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float fx = (x + 0.5f) * w / W - 0.5f, fy = (y + 0.5f) * h / H - 0.5f;
    const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    const float tx = fx - x0, ty = fy - y0;
    const int xa = min(max(x0, 0), w - 1), xb = min(max(x0 + 1, 0), w - 1), ya = min(max(y0, 0), h - 1), yb = min(max(y0 + 1, 0), h - 1);
    const uchar4 a = src[ya * w + xa], b = src[ya * w + xb], c = src[yb * w + xa], e = src[yb * w + xb];
    const float wa = (1.f - tx) * (1.f - ty), wb = tx * (1.f - ty), wc = (1.f - tx) * ty, we = tx * ty;
    const size_t at = (size_t)y * W + x;
    const float m = 1.f + kd * (1.f / 255.f) * (wa * a.w + wb * b.w + wc * c.w + we * e.w) * glut[det[at]];
    dst[at] = make_uchar4((unsigned char)fminf(m * (wa * a.x + wb * b.x + wc * c.x + we * e.x) + 0.5f, 255.f),
                          (unsigned char)fminf(m * (wa * a.y + wb * b.y + wc * c.y + we * e.y) + 0.5f, 255.f),
                          (unsigned char)fminf(m * (wa * a.z + wb * b.z + wc * c.z + we * e.z) + 0.5f, 255.f), 255);
}

// ------------------------------------------------------------------ the glow chain (screen space)
// level 0: the three slices' emission, summed where each falls on the screen (a 4 x 4 box of each)
extern "C" __global__
void lf_pre(const h4* __restrict__ E, float4* __restrict__ b, const int W, const int H,
            const h4* __restrict__ g2, const int GWd, const int GHt, const float* __restrict__ P,
            const unsigned char* __restrict__ zd, float* __restrict__ os, const int clip)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    const bool in_ = x < W && y < H;                            // (every lane runs: a row of 32 is summed, below)
    float4 m = make_float4(0.f, 0.f, 0.f, 0.f);
    float vis[NL], vcl[NL];                                     // what is hidden behind a log glows on nothing
    for (int l = 0; l < NL; ++l) { vis[l] = 0.f; vcl[l] = 0.f; }
    float sv = 0.f, sc = 0.f;                                   // (seen; hidden only by a closed fire's body: os)
    for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
        const int gx = min((int)((x + 0.25f + 0.5f * i) * GWd / W), GWd - 1);
        const int gy = min((int)((y + 0.25f + 0.5f * j) * GHt / H), GHt - 1);
        const float4 g = ld4(g2[gy * GWd + gx]);
        for (int l = 0; l < NL; ++l) vis[l] += 0.25f * SLW * slice_vis(g, zl_of(l));
        if (clip) {
            const float4 gc = make_float4(g.x > 1.99f ? -9.f : g.x, g.y > 1.99f ? -9.f : g.y,
                                          g.z > 1.99f ? -9.f : g.z, g.w > 1.99f ? -9.f : g.w);
            for (int l = 0; l < NL; ++l) vcl[l] += 0.25f * SLW * (slice_vis(gc, zl_of(l)) - slice_vis(g, zl_of(l)));
        }
    }
    #pragma unroll
    for (int l = 0; l < NL; ++l) {
        const float ax = P[P_AX0 + l], ay = P[P_AY0 + l];
        const float ex = ax * (x + 0.5f) / W + P[P_BX0 + l], ey = ay * (y + 0.5f) / H + P[P_BY0 + l];
        const float sx = 0.25f * ax / W, sy = 0.25f * ay / H;
        #pragma unroll
        for (int j = 0; j < 2; ++j) {
            #pragma unroll
            for (int i = 0; i < 2; ++i) {
                const float fx = ex + (i - 0.5f) * sx * 2.f, fy = ey + (j - 0.5f) * sy * 2.f;
                if (fx < 0.f || fx > (float)EW || fy < 0.f || fy > (float)EH) continue;
                if (!zd[((l * EH + (int)fminf(fmaxf(fy - 0.5f, 0.f), EH - 1.001f)) >> 3) * (EW >> 5)
                        + ((int)fminf(fmaxf(fx - 0.5f, 0.f), EW - 1.001f) >> 5)]) continue;     // (all nought there)
                const float4 a = bil4(E + l * EH * EW, fx, fy, EW, EH);
                m.x += vis[l] * a.x; m.y += vis[l] * a.y; m.z += vis[l] * a.z; m.w += vis[l] * a.w;
                if (clip) { const float ya = 0.2126f * a.x + 0.7152f * a.y + 0.0722f * a.z; sv += vis[l] * ya; sc += vcl[l] * ya; }
            }
        }
    }
    if (in_) b[y * W + x] = make_float4(0.25f * m.x, 0.25f * m.y, 0.25f * m.z, 0.25f * m.w);
    if (clip) {
        if (!in_) { sv = 0.f; sc = 0.f; }
        for (int o = 16; o > 0; o >>= 1) { sv += __shfl_down_sync(0xffffffffu, sv, o); sc += __shfl_down_sync(0xffffffffu, sc, o); }
        if ((threadIdx.x & 31) == 0) { atomicAdd(os, sv); atomicAdd(os + 1, sc); }
    }
}
__device__ __forceinline__ void blur_cell(const float4* src, int sw, int sh, float4* dst, int W, int H, float add, int x, int y) {
    {
        const float fx = (x + 0.5f) * sw / W, fy = (y + 0.5f) * sh / H;
        const float4 a = bil4(src, fx - 1.f, fy, sw, sh), b = bil4(src, fx + 1.f, fy, sw, sh);
        const float4 c = bil4(src, fx, fy - 1.f, sw, sh), d = bil4(src, fx, fy + 1.f, sw, sh);
        float4 o = make_float4(0.25f * (a.x + b.x + c.x + d.x), 0.25f * (a.y + b.y + c.y + d.y),
                               0.25f * (a.z + b.z + c.z + d.z), 0.25f * (a.w + b.w + c.w + d.w));
        if (add > 0.f) {
            const float4 p = dst[y * W + x];
            o.x = p.x + add * o.x; o.y = p.y + add * o.y; o.z = p.z + add * o.z; o.w = p.w + add * o.w;
        }
        dst[y * W + x] = o;
    }
}
__device__ __forceinline__ void blur_level(const float4* src, int sw, int sh, float4* dst, int W, int H, float add) {
    FOR_CELLS blur_cell(src, sw, sh, dst, W, H, add, x, y);
}
// one level of the chain as an ordinary launch: the big levels (lf_chain keeps the small ones in its one block)
extern "C" __global__
void lf_blur(const float4* src, const int sw, const int sh, float4* dst, const int W, const int H, const float add)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    blur_cell(src, sw, sh, dst, W, H, add, x, y);
}
// LIVE SHADOWS: a cell of their map is LSC x LSC pixels (the host's SHADOW_LIVE_PX); room for LSK sources; in phi:
// LV_PAR + 0 = the windows' box in b2's cells (first column, first row, columns, rows: not whole numbers; lf_chain
// fits it to the flames' light, slowly); + 1 = (windows across, up, the ease's ratio, 1 = on, 2 = on and gi is
// there); + 2 = (the fire's depth, radius x spread, least radius, most); + 3 = (what of the flames' light comes
// down through a grate's bars, the contrast, the least share that casts, 1 once eased); + 4 = the widest the box may
// be (the host's); + 5 = (how fast the box follows, a frame; how many of the light's own spreads it is half
// across; the least of the widest it may be; -).  LV_ST + k: a window's light, eased (x its place across the
// screen, in screen heights; x its place down; itself; x its spread squared).  LV_SRC + 3k: a source in the scene
// (x y z, radius), (its light, its shares of places 0 1 2), (of places 3 4 5 6).  LV_QC: 8 floats each of the
// places' light over the sources' share of it, of a place's light no source has, and of the places' light.
// LV_MAP: the map, a cell 4 half floats (V, the spot's depth, M, 1 if worked out).
#define LSC 4
#define LSK 16
#define LV_PAR 24
#define LV_ST 30
#define LV_SRC 46
#define LV_QC 94
#define LV_W 100
#define LV_MAP 116
#ifndef LV_LEAK
#define LV_LEAK 0.02f
#endif
#define NCH 7                    // the places in the flames that light the scene (LIGHT_NCH)
// down the mips and back up in ONE block (they are tiny); each level ends as itself plus every coarser one,
// which is an inverse-square pool of light.  Then the fire's light: at three places for the fuel, and all of it
// for the scene.
extern "C" __global__ void __launch_bounds__(1024)
lf_chain(float4* b0, float4* b1, float4* b2, float4* b3, float4* b4, float4* b5, const int* __restrict__ sz,
         float4* phi, const float* __restrict__ P, const float* __restrict__ hs, const float* __restrict__ os)
{
    // (what a closed fire's body hides from the camera still heats its wood: lf_pre's os; 1 for an open fire)
    const float ho = os[0] > 1e-9f ? fminf(1.f + os[1] / os[0], 8.f) : 1.f;
    // (the flames' light, whole over as drawn: what the picture's hollow flames lack, the wood and the room get)
    const float hr = hs[1] > 1e-6f ? fminf(fmaxf(hs[0] / hs[1], 1.f), 4.f) : 1.f;
    // (b0 > b1 > b2 were done before this, and b3 > b2 > b1 on the way back up come after it: lf_blur)
    blur_level(b2, sz[4], sz[5], b3, sz[6], sz[7], 0.f); __syncthreads();
    blur_level(b3, sz[6], sz[7], b4, sz[8], sz[9], 0.f); __syncthreads();
    blur_level(b4, sz[8], sz[9], b5, sz[10], sz[11], 0.f); __syncthreads();
    __shared__ float4 chs[NCH];
    __shared__ float msh[NCH];
    if (threadIdx.x < NCH && threadIdx.y == 0) {
        const int c = threadIdx.x;
        const int w4 = sz[8], hh4 = sz[9];
        const float asp = (float)sz[0] / (float)sz[1], s2 = phi[23].x;
        float cu[NCH], cv[NCH];
        for (int j = 0; j < NCH; ++j) { cu[j] = phi[16 + j].x; cv[j] = phi[16 + j].y; }
        float sx = 0.f, sy = 0.f, sz_ = 0.f;
        for (int y = 0; y < hh4; ++y) for (int x = 0; x < w4; ++x) {
            const float u = (x + 0.5f) / w4, v = (y + 0.5f) / hh4;
            float ks = 0.f, kc = 0.f;
            for (int j = 0; j < NCH; ++j) {
                const float du = (u - cu[j]) * asp, dv = v - cv[j];
                float q = 1.f / (du * du + dv * dv + s2);
                q *= q;
                ks += q;
                if (j == c) kc = q;
            }
            const float wt = kc / ks;
            const float4 e = b4[y * w4 + x];
            sx += wt * e.x; sy += wt * e.y; sz_ += wt * e.z;
        }
        chs[c] = make_float4(sx, sy, sz_, 0.2126f * sx + 0.7152f * sy + 0.0722f * sz_);
        msh[c] = phi[16 + c].w > 0.5f ? phi[16 + c].z : -1.f;
    }
    __syncthreads();
    // LIVE SHADOWS' sources: the flames' light in b2's cells (as lf_pre drew it and lf_blur brought it down: nothing
    // pooled into it yet), gathered by windows over a box that overlap as tents do (every cell's light is shared
    // among the windows round it, the shares making one): what is in each, where its middle is, how spread.  The
    // box follows the flames: the middle of all the light in the widest box the host allows and so many of its own
    // spreads each way, eased over most of a second, so the windows are all on the fire whatever its size.
    // A column of the block's threads a window, each thread its own rows of the box (one thread for a window was
    // half a millisecond on the P4000: a thread alone is slow), then the window's thread in row 1 sums them; the
    // other sixteen columns the same for the whole light.
    __shared__ float4 lvp[32][LSK], lvf[32][16], lvc[16];
    __shared__ float lvg[32][16], lvd[16];
    const bool lvon = phi[LV_PAR + 1].w > 0.5f && blockDim.y <= 32 && blockDim.x >= 32;
    const float4 lbx = phi[LV_PAR], lgp = phi[LV_PAR + 1], lwd = phi[LV_PAR + 4];
    const int lw2 = sz[4], lh2 = sz[5];
    const float lasp = (float)sz[0] / (float)sz[1];
    float luc = 0.f, lvm = 0.f;                                  // (a window's own middle: across in screen heights, down)
    if (lvon && (int)threadIdx.x < LSK) {
        const int k = threadIdx.x, gx = (int)lgp.x, gy = (int)lgp.y;
        float ys = 0.f, us = 0.f, vs = 0.f, rr = 0.f;
        if (k < gx * gy) {
            const int kx = k % gx, ky = k / gx;
            luc = (lbx.x + (kx + 0.5f) * lbx.z / gx) / lw2 * lasp; lvm = (lbx.y + (ky + 0.5f) * lbx.w / gy) / lh2;
            const int i0 = max((int)floorf(lbx.x), 0), i1 = min((int)ceilf(lbx.x + lbx.z), lw2);
            const int j0 = max((int)floorf(lbx.y), 0), j1 = min((int)ceilf(lbx.y + lbx.w), lh2);
            for (int j = j0 + threadIdx.y; j < j1; j += blockDim.y) {
                const float ty = fminf(fmaxf((j + 0.5f - lbx.y) * gy / lbx.w - 0.5f, 0.f), gy - 1.f);
                const float wy = 1.f - fabsf(ty - ky);
                if (wy <= 0.f) continue;
                const float dv = (j + 0.5f) / lh2 - lvm;
                for (int i = i0; i < i1; ++i) {
                    const float tx = fminf(fmaxf((i + 0.5f - lbx.x) * gx / lbx.z - 0.5f, 0.f), gx - 1.f);
                    const float wx = 1.f - fabsf(tx - kx);
                    if (wx <= 0.f) continue;
                    const float4 e = b2[j * lw2 + i];
                    const float ye = wx * wy * fmaxf(0.2126f * e.x + 0.7152f * e.y + 0.0722f * e.z, 0.f);
                    const float du = (i + 0.5f) / lw2 * lasp - luc;
                    ys += ye; us += ye * du; vs += ye * dv; rr += ye * (du * du + dv * dv);
                }
            }
        }
        lvp[threadIdx.y][k] = make_float4(us, vs, ys, rr);
    } else if (lvon && (int)threadIdx.x < 32) {
        const int c = threadIdx.x - 16;
        const int i0 = max((int)lwd.x, 0), i1 = min((int)ceilf(lwd.x + lwd.z), lw2);
        const int j0 = max((int)lwd.y, 0), j1 = min((int)ceilf(lwd.y + lwd.w), lh2);
        float s0 = 0.f, sx = 0.f, sy = 0.f, sxx = 0.f, syy = 0.f;
        for (int j = j0 + threadIdx.y; j < j1; j += blockDim.y)
            for (int i = i0 + c; i < i1; i += 16) {
                const float4 e = b2[j * lw2 + i];
                const float ye = fmaxf(0.2126f * e.x + 0.7152f * e.y + 0.0722f * e.z, 0.f);
                const float X = i + 0.5f - i0, Y = j + 0.5f - j0;    // (cells from the widest box's corner)
                s0 += ye; sx += ye * X; sy += ye * Y; sxx += ye * X * X; syy += ye * Y * Y;
            }
        lvf[threadIdx.y][c] = make_float4(s0, sx, sy, sxx); lvg[threadIdx.y][c] = syy;
    }
    __syncthreads();
    if (lvon && threadIdx.y == 1 && (int)threadIdx.x < LSK) {
        const int k = threadIdx.x;
        if (k < (int)lgp.x * (int)lgp.y) {
            float ys = 0.f, us = 0.f, vs = 0.f, rr = 0.f;
            for (int r = 0; r < (int)blockDim.y; ++r) { const float4 q = lvp[r][k]; us += q.x; vs += q.y; ys += q.z; rr += q.w; }
            if (ys > 1e-12f) rr = fmaxf(rr - (us * us + vs * vs) / ys, 0.f);      // (the spread about the light's middle)
            // (kept as sums about the screen's own corner: the box may move under them)
            const float4 nw = make_float4(us + ys * luc, vs + ys * lvm, ys, rr);
            float4 st = phi[LV_ST + k];
            const float a = 1.f - __powf(1.f - P[P_LEASE], lgp.z);
            if (phi[LV_PAR + 3].w < 0.5f) st = nw;
            else { st.x += a * (nw.x - st.x); st.y += a * (nw.y - st.y); st.z += a * (nw.z - st.z); st.w += a * (nw.w - st.w); }
            phi[LV_ST + k] = st;
        }
    } else if (lvon && threadIdx.y == 1 && (int)threadIdx.x < 32) {
        const int c = threadIdx.x - 16;
        float4 f = make_float4(0.f, 0.f, 0.f, 0.f);
        float g = 0.f;
        for (int r = 0; r < (int)blockDim.y; ++r) { const float4 q = lvf[r][c]; f.x += q.x; f.y += q.y; f.z += q.z; f.w += q.w; g += lvg[r][c]; }
        lvc[c] = f; lvd[c] = g;
    }
    __syncthreads();
    if (lvon && threadIdx.y == 1 && threadIdx.x == 16) {
        const float4 fq = phi[LV_PAR + 5];
        float s0 = 0.f, sx = 0.f, sy = 0.f, sxx = 0.f, syy = 0.f;
        for (int c = 0; c < 16; ++c) { s0 += lvc[c].x; sx += lvc[c].y; sy += lvc[c].z; sxx += lvc[c].w; syy += lvd[c]; }
        float4 tg = lwd;
        if (fq.y > 0.f && s0 > 1e-9f) {
            const float mx = sx / s0, my = sy / s0;
            const float hx = fminf(fmaxf(fq.y * sqrtf(fmaxf(sxx / s0 - mx * mx, 0.f)), 0.5f * fq.z * lwd.z), 0.5f * lwd.z);
            const float hy = fminf(fmaxf(fq.y * sqrtf(fmaxf(syy / s0 - my * my, 0.f)), 0.5f * fq.z * lwd.w), 0.5f * lwd.w);
            const float cx = fminf(fmaxf(mx, hx), lwd.z - hx), cy = fminf(fmaxf(my, hy), lwd.w - hy);
            tg = make_float4(max((int)lwd.x, 0) + cx - hx, max((int)lwd.y, 0) + cy - hy, 2.f * hx, 2.f * hy);
        }
        const float a = phi[LV_PAR + 3].w < 0.5f ? 1.f : fq.x;
        phi[LV_PAR] = make_float4(lbx.x + a * (tg.x - lbx.x), lbx.y + a * (tg.y - lbx.y), lbx.z + a * (tg.z - lbx.z), lbx.w + a * (tg.w - lbx.w));
    }
    blur_level(b5, sz[10], sz[11], b4, sz[8], sz[9], 1.f); __syncthreads();
    blur_level(b4, sz[8], sz[9], b3, sz[6], sz[7], 1.f); __syncthreads();
    if (threadIdx.x < 3 && threadIdx.y == 0)
    {
        const float4 f_ = bil4(b3, P[P_CU0 + 2 * threadIdx.x] * sz[6], P[P_CV0 + 2 * threadIdx.x] * sz[7], sz[6], sz[7]);
        phi[threadIdx.x] = make_float4(hr * ho * f_.x, hr * ho * f_.y, hr * ho * f_.z, f_.w);
    }     // (the fuel's radiant heat reads these)
    // What the picture is lit by: ALL the flames' light, wherever on the screen they are now, shared among NCH
    // places in the flames (phi[4..6] and phi[12..15]; where on the screen each is: phi[16 + c].xy, setup).  b4 (as
    // it came down the chain: chs, above) is the flames' light in 30 x 16 cells; each cell's goes to the places by
    // how near them it is on the screen (1 / (distance^2 + s^2)^2, the shares of a cell making one), so a tongue that
    // leans or a side that flares brightens the places it is at and no others.  The whole is what it always was: b5's mean x the area of scene
    // the screen shows at the fire (P_LNORM), colour by colour, however it is shared.  phi[23] = (s^2, how far a
    // place's share swings from its usual one (1: as the flames do), the usual share's ease, 0); phi[16 + c].z = the
    // usual share.
    if (threadIdx.x < NCH && threadIdx.y == 0) {
        const int c = threadIdx.x;
        const int w5 = sz[10], h5 = sz[11];
        float tx = 0.f, ty = 0.f, tz = 0.f, yt = 0.f;
        for (int i = 0; i < w5 * h5; ++i) { const float4 e = b5[i]; tx += e.x; ty += e.y; tz += e.z; }
        for (int j = 0; j < NCH; ++j) yt += chs[j].w;
        const float g = phi[23].y;
        float rx = 0.f, ry = 0.f, rz = 0.f, fc = 1.f, shc = 1.f / NCH;
        for (int j = 0; j < NCH; ++j) {
            const float sh = yt > 1e-12f ? chs[j].w / yt : 1.f / NCH;
            const float m = msh[j] >= 0.f ? msh[j] : sh;
            const float fj = sh > 1e-9f ? fmaxf(m + g * (sh - m), 0.f) / sh : 0.f;
            rx += chs[j].x * fj; ry += chs[j].y * fj; rz += chs[j].z * fj;
            if (j == c) { fc = fj; shc = sh; }
        }
        const float k = hr * P[P_LNORM] / (float)(w5 * h5);
        const float gx = k * tx * (rx > 1e-12f ? chs[c].x * fc / rx : 1.f / NCH);
        const float gy = k * ty * (ry > 1e-12f ? chs[c].y * fc / ry : 1.f / NCH);
        const float gz = k * tz * (rz > 1e-12f ? chs[c].z * fc / rz : 1.f / NCH);
        const int row = c < 3 ? 4 + c : 9 + c;
        const float4 was = phi[row];
        const float a = was.w > 0.5f ? P[P_LEASE] : 1.f;
        phi[row] = make_float4(was.x + a * (gx - was.x), was.y + a * (gy - was.y), was.z + a * (gz - was.z), 1.f);
        const float m0 = msh[c] >= 0.f ? msh[c] : shc;
        const float am = 1.f - __powf(1.f - P[P_LEASE], phi[23].z);
        phi[16 + c] = make_float4(phi[16 + c].x, phi[16 + c].y, m0 + am * (shc - m0), 1.f);
    }
    // The embers' light on the room follows the fuel's glow (P_FEMB, which the host reads twice a second), eased here
    // so it never steps (phi[3].x).
    if (threadIdx.x == 3 && threadIdx.y == 0) {
        const float4 was = phi[3];
        const float a = was.w > 0.5f ? 1.f - __powf(1.f - P[P_LEASE], EMBER_EASE_R) : 1.f;
        phi[3] = make_float4(was.x + a * (P[P_FEMB] - was.x), 0.f, 0.f, 1.f);
    }
}

// ------------------------------------------------------------------ the pile (static pre-pass)
struct Hit { float t; float3 n; float s; float rho; int cap; float3 tilt; };
__device__ __forceinline__ float3 f3(float x, float y, float z) { return make_float3(x, y, z); }
__device__ __forceinline__ float dot3(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
__device__ __forceinline__ float3 add3(float3 a, float3 b) { return f3(a.x + b.x, a.y + b.y, a.z + b.z); }
__device__ __forceinline__ float3 sub3(float3 a, float3 b) { return f3(a.x - b.x, a.y - b.y, a.z - b.z); }
__device__ __forceinline__ float3 mul3(float3 a, float k) { return f3(a.x * k, a.y * k, a.z * k); }
__device__ __forceinline__ float3 cross3(float3 a, float3 b) {
    return f3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x);
}
__device__ __forceinline__ float3 norm3(float3 a) { return mul3(a, rsqrtf(dot3(a, a) + 1e-12f)); }
__device__ __forceinline__ float3 mix3(float3 a, float3 b, float t) {
    return f3(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t);
}
// a log: G = {A (one end, 3), w (unit axis, 3), length, radius}.  Ray o + t d against the capped cylinder.
__device__ bool log_hit(const float* __restrict__ G, float3 o, float3 d, Hit* hit, float tmax)
{
    const float3 A = f3(G[0], G[1], G[2]), w = f3(G[3], G[4], G[5]);
    const float Lg = G[6], r = G[7];
    const float3 oc = sub3(o, A);
    const float dw = dot3(d, w), ow = dot3(oc, w);
    const float3 dp = sub3(d, mul3(w, dw)), op = sub3(oc, mul3(w, ow));
    const float a = dot3(dp, dp), b = dot3(op, dp), c = dot3(op, op) - r * r;
    const float disc = b * b - a * c;
    if (disc < 0.f || a < 1e-12f) return false;
    const float sq = sqrtf(disc);
    float t = (-b - sq) / a;
    float s = ow + t * dw;
    if (s >= 0.f && s <= Lg) {
        if (t <= 1e-4f || t >= tmax) return false;
        hit->t = t; hit->n = mul3(add3(op, mul3(dp, t)), 1.f / r); hit->s = s; hit->rho = 1.f; hit->cap = 0;
        return true;
    }
    if (fabsf(dw) < 1e-9f) return false;
    const float se = s < 0.f ? 0.f : Lg;
    t = (se - ow) / dw;
    if (t <= 1e-4f || t >= tmax) return false;
    const float3 pp = add3(op, mul3(dp, t));
    const float r2 = dot3(pp, pp);
    if (r2 > r * r) return false;
    hit->t = t; hit->n = mul3(w, s < 0.f ? -1.f : 1.f); hit->s = se; hit->rho = sqrtf(r2) / r; hit->cap = 1;
    return true;
}
__device__ __forceinline__ float log_sdf(const float* __restrict__ G, float3 p) {
    const float3 pa = sub3(p, f3(G[0], G[1], G[2])), w = f3(G[3], G[4], G[5]);
    const float s = dot3(pa, w);
    const float3 pr = sub3(pa, mul3(w, s));
    const float dx = sqrtf(dot3(pr, pr)) - G[7], dy = fabsf(s - 0.5f * G[6]) - 0.5f * G[6];
    const float ox = fmaxf(dx, 0.f), oy = fmaxf(dy, 0.f);
    return fminf(fmaxf(dx, dy), 0.f) + sqrtf(ox * ox + oy * oy);
}
// The way p -> p + d (t in 0..1) at its nearest to the stretch a -> a + e: how far apart, and where (t, and s along
// the stretch).
__device__ __forceinline__ float seg_near(const float3 p, const float3 d, const float3 a, const float3 e, float* tt, float* ss)
{
    const float3 r = sub3(p, a);
    const float A = dot3(d, d), E = dot3(e, e), F = dot3(e, r), B = dot3(d, e), C = dot3(d, r);
    const float den = A * E - B * B, iA = 1.f / fmaxf(A, 1e-12f);
    float t = den > 1e-12f ? fminf(fmaxf((B * F - C * E) / den, 0.f), 1.f) : 0.f;
    float u = E > 1e-12f ? (B * t + F) / E : 0.f;
    if (u < 0.f) { u = 0.f; t = fminf(fmaxf(-C * iA, 0.f), 1.f); }
    else if (u > 1.f) { u = 1.f; t = fminf(fmaxf((B - C) * iA, 0.f), 1.f); }
    const float3 q = sub3(add3(r, mul3(d, t)), mul3(e, u));
    *tt = t; *ss = u;
    return sqrtf(dot3(q, q));
}
// How much of a ball of flame (radius R, at the far end of a way `len` long) shows past something whose edge is c
// clear of the way (c < 0: the way goes through it) at t along it: the ball seen from the way's start is R t wide
// there, so the shadow's edge is as soft as the flame is big and the thing is far from what it falls on.  What
// the flame's own middle is inside of (a place is where the pile was when the fire was laid, and logs move) hides
// nothing: the flame is round it, not behind it.
__device__ __forceinline__ float soft_vis(const float c, const float t, const float R, const float len) {
    const float w = R * t + 0.004f;
    return 1.f - (1.f - smooth(-w, w, c)) * smooth(0.3f * R, 1.0f * R, (1.f - t) * len);
}
// ... past a log (a round bar with its ends eased; nearest at the way's very start: it is the log the way leaves)
__device__ __forceinline__ float log_soft(const float* __restrict__ G, const float3 p, const float3 d, const float R, const float len) {
    const float r = G[7], in = fminf(0.5f * r, 0.5f * G[6]);
    const float3 w = f3(G[3], G[4], G[5]);
    float t, u;
    const float dist = seg_near(p, d, add3(f3(G[0], G[1], G[2]), mul3(w, in)), mul3(w, G[6] - 2.f * in), &t, &u);
    if (t <= 1e-5f) return 1.f;
    return soft_vis(dist - r, t, R, len);
}
__device__ float pile_sdf(const float* __restrict__ LG, int nl, float3 p, int skip) {
    float d = 1e9f;
    for (int j = 0; j < nl; ++j) if (j != skip && LG[8 * j + 7] > 0.f) d = fminf(d, log_sdf(LG + 8 * j, p));
    return d;
}
// how hard this spot has burnt: most in the middle of the pile
__device__ __forceinline__ float burnt(float3 p) {
    const float dx = p.x, dz = p.z * 1.25f;
    return 1.f - smooth(0.10f, 0.30f, sqrtf(dx * dx + dz * dz));
}
// ------------------------------------------------------------------ the fuel: what each log's surface is doing
// Every log carries a small map of its surface, NU patches along by NV round (after Pirk et al. 2017,
// "Interactive Wood Combustion for Botanical Tree Models": a surface temperature, the wood left, the char over
// it, the moisture; the wood gives off its gas between 150 and 450 C, slower under a thicker char; and FlameForge
// 2024: the char itself burns, far slower, where it is hot and has air, and leaves ash).
//   FA = {Ts (0 = room, 1 = 1700 K), wood left (share of the log's first radius), char (same), moisture}
//   FB = {gas given off (1 = a patch burning freely), glow (the char burning, 0..1), ash skin (0..1), steam}
//   FC = {the gas's heat by the patch, the flame's glow on it, the air's speed past it (m/s), the air's oxygen}
// (FC eased in real time; the rest runs on the fuel's clock, which burn_speed scales.)  LX = {first radius, .., ..}
// per log.  The hearth floor has a map of the same kind, BW x BD: bed = {heat, char, ash, glow}.
// a log's own frame: e1 looks up and forward, e2 is round from it (phi = atan2(n.e2, n.e1): as the bark is laid)
__device__ __forceinline__ void log_frame(const float* __restrict__ G, float3* e1, float3* e2) {
    const float3 w = f3(G[3], G[4], G[5]);
    const float3 c0 = f3(0.f, -0.6f, -0.8f);
    *e1 = norm3(sub3(mul3(w, dot3(c0, w)), c0)); *e2 = cross3(w, *e1);
}
// where on log G the point p is nearest: u along (0..1), v round (0..1), and the way out of the wood there
__device__ __forceinline__ void log_uv(const float* __restrict__ G, float3 p, float* u, float* v, float3* n) {
    const float3 pa = sub3(p, f3(G[0], G[1], G[2])), w = f3(G[3], G[4], G[5]);
    const float s = dot3(pa, w);
    const float3 pr = sub3(pa, mul3(w, s));
    float3 e1, e2; log_frame(G, &e1, &e2);
    const float rl = sqrtf(dot3(pr, pr)) + 1e-9f;
    const float3 nr = mul3(pr, 1.f / rl);
    *v = atan2f(dot3(nr, e2), dot3(nr, e1)) * (1.f / 6.2831853f) + 0.5f;
    *u = fminf(fmaxf(s / G[6], 0.f), 1.f);
    *n = (s < 0.f && rl < G[7]) ? mul3(w, -1.f) : ((s > G[6] && rl < G[7]) ? w : nr);
}
// a log's map at (u, v): bilinear, and round the log
__device__ __forceinline__ float4 fsamp(const float4* __restrict__ S, int j, float u, float v) {
    const float fu = fminf(fmaxf(u * NU - 0.5f, 0.f), NU - 1.001f);
    float fv = v * NV - 0.5f; fv -= floorf(fv * (1.f / NV)) * NV;
    const int u0 = (int)fu, v0 = min((int)fv, NV - 1), v1 = (v0 + 1) % NV;
    const float tu = fu - u0, tv = fminf(fv - v0, 1.f), uu = 1.f - tu, uv = 1.f - tv;
    const float4* p = S + (size_t)j * NV * NU;
    const float4 a = p[v0 * NU + u0], b = p[v0 * NU + u0 + 1], c = p[v1 * NU + u0], d = p[v1 * NU + u0 + 1];
    return make_float4(uv * (uu * a.x + tu * b.x) + tv * (uu * c.x + tu * d.x),
                       uv * (uu * a.y + tu * b.y) + tv * (uu * c.y + tu * d.y),
                       uv * (uu * a.z + tu * b.z) + tv * (uu * c.z + tu * d.z),
                       uv * (uu * a.w + tu * b.w) + tv * (uu * c.w + tu * d.w));
}
// A log as it has burnt.  Its surface stands off its axis by the wood and the char each patch of it still has (FA
// at (u, v), times the log's first radius r0; less by `sink`, a spent piece going into the bed): out of round,
// thin where it has burnt most, nothing where it has burnt away.
// Between patches it goes over in a curve that is level at each patch's middle (a block that has dropped off leaves
// a pit with a floor and walls, not a dent with a point), and the patches' edges waver (they are not a grid).
// The end's edge burns from two faces at once, so it rounds off about as deep as the wood has burnt back (a sawn end
// stays crisp; a log half burnt has ends like a loaf's).
__device__ __forceinline__ float prof_at(const float4* __restrict__ FA, int j, float r0, float sink, float invL, float u, float v) {
    const float wu = vnoise(u * 23.f + 7.1f * j, v * 11.f, 911u) - 0.5f, wv = vnoise(u * 19.f, v * 13.f + 3.7f * j, 912u) - 0.5f;
    const float fu = fminf(fmaxf((u + 0.5f * wu / NU) * NU - 0.5f, 0.f), NU - 1.001f);
    float fv = (v + 0.5f * wv / NV) * NV - 0.5f; fv -= floorf(fv * (1.f / NV)) * NV;
    const int u0 = (int)fu, v0 = min((int)fv, NV - 1), v1 = (v0 + 1) % NV;
    float tu = fu - u0, tv = fminf(fv - v0, 1.f);
    tu = tu * tu * (3.f - 2.f * tu); tv = tv * tv * (3.f - 2.f * tv);
    const float4* p = FA + (size_t)j * NV * NU;
    const float4 a = p[v0 * NU + u0], b = p[v0 * NU + u0 + 1], c = p[v1 * NU + u0], d = p[v1 * NU + u0 + 1];
    float R = r0 * ((1.f - tv) * ((1.f - tu) * (a.y + a.z) + tu * (b.y + b.z)) + tv * ((1.f - tu) * (c.y + c.z) + tu * (d.y + d.z))) * (1.f - sink);
    const float q = fminf(0.8f * fmaxf(r0 - R, 0.f) + 0.002f, 0.6f * R);
    const float e = fmaxf(fminf(u, 1.f - u), 0.f) / invL;
    if (e < q) { const float k = q - e; R -= q - sqrtf(fmaxf(q * q - k * k, 0.f)); }
    return R;
}
// (how far outside that surface the point A + pa is; and where on the log: s along, rr from the axis, v round)
__device__ __forceinline__ float prof_f(const float4* __restrict__ FA, int j, float r0, float sink, float invL,
                                        float3 w, float3 e1, float3 e2, float3 pa, float* s_, float* rr_, float* v_) {
    const float s = dot3(pa, w);
    const float3 pr = sub3(pa, mul3(w, s));
    const float rr = sqrtf(dot3(pr, pr));
    const float v = atan2f(dot3(pr, e2), dot3(pr, e1)) * (1.f / 6.2831853f) + 0.5f;
    *s_ = s; *rr_ = rr; *v_ = v;
    return rr - prof_at(FA, j, r0, sink, invL, s * invL, v);
}
// Ray o + t d against it: through the cylinder that holds it (radius rb about the axis) in steps, then halved to
// the surface.  hit->n is the way out from the axis there (as for the plain cylinder: the bark is laid by it);
// hit->tilt what to add to that for the surface's own slope.
// LS, a log's shape block: {its first radius, in use, the radius that holds all of it, how far sunk (a spent
// piece going into the bed), then where the map's axis lies from the body's: so far up its frame's e1, e2, 0, 0}.
// A log that has burnt flat underneath is not round about the axis it was laid on: the pile's capsule is the
// round that fits what is left of it, and the map's axis stands off from that capsule's by this much.
__device__ bool log_hit_prof(const float* __restrict__ G, const float4* __restrict__ FA, const int j,
                             const float* __restrict__ S, float3 o, float3 d, Hit* hit, float tmax)
{
    const float r0 = S[0], rb = S[2] > 0.f ? S[2] : 1.02f * S[0], sink = S[3];
    const float3 w = f3(G[3], G[4], G[5]);
    float3 e1, e2; log_frame(G, &e1, &e2);
    const float3 A = add3(f3(G[0], G[1], G[2]), add3(mul3(e1, S[4]), mul3(e2, S[5])));
    const float Lg = G[6];
    const float3 oc = sub3(o, A);
    const float dw = dot3(d, w), ow = dot3(oc, w);
    const float3 dp = sub3(d, mul3(w, dw)), op = sub3(oc, mul3(w, ow));
    const float a = dot3(dp, dp), b = dot3(op, dp), c = dot3(op, op) - rb * rb;
    float t0, t1;
    if (a < 1e-12f) { if (c > 0.f) return false; t0 = -1e9f; t1 = 1e9f; }
    else {
        const float disc = b * b - a * c;
        if (disc < 0.f) return false;
        const float sq = sqrtf(disc);
        t0 = (-b - sq) / a; t1 = (-b + sq) / a;
    }
    bool end = false;                                             // it comes in through an end
    if (fabsf(dw) > 1e-9f) {
        const float ta = -ow / dw, tb = (Lg - ow) / dw;
        const float te = fminf(ta, tb), tx = fmaxf(ta, tb);
        if (te > t0) { t0 = te; end = true; }
        t1 = fminf(t1, tx);
    } else if (ow < 0.f || ow > Lg) return false;
    if (t0 < 1e-4f) { t0 = 1e-4f; end = false; }
    t1 = fminf(t1, tmax);
    if (t1 <= t0) return false;
    const float invL = 1.f / Lg;
    float s, rr, v;
    float tp = t0, th = -1.f;
    float f = prof_f(FA, j, r0, sink, invL, w, e1, e2, add3(oc, mul3(d, t0)), &s, &rr, &v);
    if (f <= 0.f) {
        if (end) {                                                // the end's face, as far out as the log still is there
            const float se = s < 0.5f * Lg ? 0.f : Lg;
            hit->t = t0; hit->n = mul3(w, se > 0.f ? 1.f : -1.f); hit->s = se; hit->rho = rr / fmaxf(rr - f, 1e-5f);
            hit->cap = 1; hit->tilt = f3(0.f, 0.f, 0.f);
            return true;
        }
        th = t0;                                                  // (the surface at its fullest)
    } else {
        const int N = min(40, max(8, (int)((t1 - t0) * (1.f / 0.006f)) + 1));
        const float dt = (t1 - t0) / N;
        for (int k = 1; k <= N; ++k) {
            const float t = t0 + k * dt;
            f = prof_f(FA, j, r0, sink, invL, w, e1, e2, add3(oc, mul3(d, t)), &s, &rr, &v);
            if (f <= 0.f) {
                float lo = tp, hi = t;
                for (int m = 0; m < 5; ++m) {
                    const float tm = 0.5f * (lo + hi);
                    if (prof_f(FA, j, r0, sink, invL, w, e1, e2, add3(oc, mul3(d, tm)), &s, &rr, &v) <= 0.f) hi = tm; else lo = tm;
                }
                th = hi;
                break;
            }
            tp = t;
        }
        if (th < 0.f) return false;
    }
    prof_f(FA, j, r0, sink, invL, w, e1, e2, add3(oc, mul3(d, th)), &s, &rr, &v);
    const float3 pa = add3(oc, mul3(d, th));
    const float3 nr = mul3(sub3(pa, mul3(w, s)), 1.f / fmaxf(rr, 1e-6f));
    const float3 tg = cross3(w, nr);
    const float u = s * invL, du = 0.5f / NU, dv = 0.5f / NV;
    const float ps = (prof_at(FA, j, r0, sink, invL, u + du, v) - prof_at(FA, j, r0, sink, invL, u - du, v)) * (NU * invL);
    const float pv = (prof_at(FA, j, r0, sink, invL, u, v + dv) - prof_at(FA, j, r0, sink, invL, u, v - dv)) * (NV * (1.f / 6.2831853f)) / fmaxf(rr, 0.004f);
    const float3 nd = norm3(sub3(sub3(nr, mul3(w, ps)), mul3(tg, pv)));
    hit->t = th; hit->n = nr; hit->s = fminf(fmaxf(s, 0.f), Lg); hit->rho = 1.f; hit->cap = 0; hit->tilt = sub3(nd, nr);
    return true;
}
// the bed's map at a place on the floor
__device__ __forceinline__ float4 bsamp(const float4* __restrict__ bed, float x, float z) {
    return bil4(bed, (x - BEDX0) * (BW / BEDW), (z - BEDZ0) * (BD / BEDD), BW, BD);
}
// the gas at a point in the room: between the slices it lies between, the nearest beyond them
template <typename S>
__device__ __forceinline__ float4 gas_at(const S sc, float3 q) {
    const float fx = (q.x - DOMX0) * (GW / DOMW), fy = (1.f - fmaxf(q.y, 0.002f) / DOMH) * GH;
    int l0 = 0;
    for (int l = 1; l < NL - 1; ++l) if (q.z >= zl_of(l)) l0 = l;
    const float t = fminf(fmaxf((q.z - zl_of(l0)) / (zl_of(l0 + 1) - zl_of(l0)), 0.f), 1.f);
    const float4 a = sbil(sc, l0, fx, fy), b = sbil(sc, l0 + 1, fx, fy);
    return make_float4(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t, a.w + (b.w - a.w) * t);
}
__device__ __forceinline__ float pow4(float x) { x *= x; return x * x; }
// absolute temperature over 1700 K, to the fourth: what a surface radiates
__device__ __forceinline__ float rad4(float Ts) { return pow4(0.176f + 0.824f * Ts); }
// the flames' glow falling on a surface at p facing n (the three places the scene's light is read at)
__device__ __forceinline__ float flame_glow(const float4* __restrict__ phi, float3 p, float3 n) {
    const float px[3] = {-0.15f, 0.f, 0.15f}, py[3] = {0.21f, 0.27f, 0.21f};
    float e = 0.f;
    for (int c = 0; c < 3; ++c) {
        const float3 dl = sub3(f3(px[c], py[c], 0.f), p);
        const float r2 = dot3(dl, dl);
        const float cs = dot3(n, dl) * rsqrtf(r2 + 1e-9f);
        const float lum = 0.2126f * phi[c].x + 0.7152f * phi[c].y + 0.0722f * phi[c].z;
        e += lum * fmaxf((cs + 0.15f) * (1.f / 1.15f), 0.f) * 0.03f / (r2 + 0.03f);
    }
    return e;
}

// one step of every patch of every log
extern "C" __global__
void lf_fuel(const float4* __restrict__ A0, float4* __restrict__ A1, float4* __restrict__ B, float4* __restrict__ C,
             const float* __restrict__ LG, const float* __restrict__ LX, const h4* __restrict__ sc_,
             const float2* __restrict__ vel, const float4* __restrict__ phi, const float4* __restrict__ bed,
             const float* __restrict__ P, float4* __restrict__ D, float* __restrict__ BIN, const float* __restrict__ LS)
{
    const HR sc{sc_};
    const int iu = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (iu >= NU || yy >= NV * MAX_LOGS) return;
    const int j = yy / NV, iv = yy - j * NV, i = yy * NU + iu;
    const float* G = LG + 8 * j;
    const float r0 = LX[4 * j];
    float4 a = A0[i];
    if (G[7] <= 0.f || r0 <= 0.f || LX[4 * j + 1] > 2.5f) { A1[i] = a; return; }
    float4 b = B[i], c = C[i];
    float3 e1, e2; log_frame(G, &e1, &e2);
    const float3 w = f3(G[3], G[4], G[5]);
    const float ang = ((iv + 0.5f) / NV - 0.5f) * 6.2831853f;
    const float3 n = add3(mul3(e1, cosf(ang)), mul3(e2, sinf(ang)));
    // (the patch is where the log's surface is now: not on the cylinder it began as; about the map's own axis)
    const float3 ax = add3(f3(G[0], G[1], G[2]), add3(mul3(e1, LS[8 * j + 4]), mul3(e2, LS[8 * j + 5])));
    const float3 p = add3(add3(ax, mul3(w, (iu + 0.5f) / NU * G[6])), mul3(n, fmaxf(r0 * (a.y + a.z), 0.004f)));
    const float3 q1 = add3(p, mul3(n, 0.007f)), q2 = add3(p, mul3(n, 0.022f));
    // what it faces: another log close by, or the bed
    float Tk = 0.f, enc = 0.f, touch = 0.f;
    {
        float dk = 1e9f; int k = -1;
        for (int m = 0; m < MAX_LOGS; ++m) {
            if (m == j || LG[8 * m + 7] <= 0.f) continue;
            const float d = log_sdf(LG + 8 * m, q2);
            if (d < dk) { dk = d; k = m; }
        }
        if (k >= 0 && dk < 0.04f) {
            float u, v; float3 nn;
            log_uv(LG + 8 * k, q2, &u, &v, &nn);
            Tk = fsamp(A0, k, u, v).x;
            enc = 1.f - smooth(-0.005f, 0.04f, dk);
            touch = 1.f - smooth(-0.016f, -0.004f, dk);
        }
        float wb = 1.f - smooth(0.f, 0.045f, q2.y);
        if (P[P_FBEDR] > 0.f && n.y < 0.f && p.y < 0.45f) {
            // ... or the bed from higher up: the underside of a log held clear of the hearth (on fire-dogs, in a
            // basket, propped on another) looks down on the embers and is heated by their glow as far as it sees
            // them: from h above a bed some FBEDR across, about 1 / (1 + (h / FBEDR)^2) of what it sees is bed.
            // Not through another log: one in the way is what it faces instead (and is found above when close).
            const float hb = p.y * (1.f / P[P_FBEDR]);
            float vf = smooth(0.f, 0.6f, -n.y) / (1.f + hb * hb);
            for (int m = 0; m < MAX_LOGS && vf > 0.f; ++m) {
                if (m == j || LG[8 * m + 7] <= 0.f) continue;
                if (log_sdf(LG + 8 * m, f3(p.x, 0.5f * p.y, p.z)) < 0.006f || log_sdf(LG + 8 * m, f3(p.x, 0.03f, p.z)) < 0.006f)
                    vf = 0.f;
            }
            wb = fmaxf(wb, vf);
        }
        if (wb > 0.f) {
            const float Tb = bsamp(bed, q2.x, q2.z).x;
            Tk = (enc * Tk + wb * Tb) / (enc + wb);
            enc = fmaxf(enc, wb);
            touch = fmaxf(touch, 0.7f * (1.f - smooth(0.f, 0.012f, q2.y)));
        }
    }
    {   // the gas next to it, eased in real time (the fuel's clock may run far faster than the flames')
        const float4 g1 = gas_at(sc, q1), g2 = gas_at(sc, q2);
        float Tg = fmaxf(g1.z, 0.85f * g2.z);
        Tg = Tg + (Tk - Tg) * touch;
        const float O = g1.y * (1.f - touch);
        const int l = slice_of(q2.z);
        const float2 u = vbil(vel, l, (q2.x - DOMX0) * (VW / DOMW), (1.f - fmaxf(q2.y, 0.002f) / DOMH) * VH);
        const float spd = sqrtf(u.x * u.x + u.y * u.y) * (DOMW / VW);
        // the flame standing off the surface shines on it: soot's glow met going out from the patch, and up
        float fl = 0.f;
        const float fd[4] = {0.028f, 0.052f, 0.082f, 0.12f}, fw[4] = {0.3f, 0.3f, 0.25f, 0.15f};
        for (int m = 0; m < 4; ++m) {
            const float4 g = gas_at(sc, add3(add3(p, mul3(n, fd[m])), f3(0.f, 0.5f * fd[m], 0.f)));
            fl += fw[m] * fminf(6.f * g.w, 1.f) * rad4(g.z);      // (a few cm of sooty flame is nearly opaque)
        }
        const float k = 1.f - __expf(-P[P_FRT] * (1.f / 0.35f));
        c.x += (Tg - c.x) * k; c.y += (fl * (1.f - touch) - c.y) * k; c.z += (spd - c.z) * k; c.w += (O - c.w) * k;
    }
    const float Er = c.y + 0.25f * flame_glow(phi, p, n);
    // wood is not even: bark, knots, a split
    const float gr = 0.6f + 0.8f * vnoise(iu * 0.6f + 13.f * j, iv * 0.8f + 5.f * j, (unsigned)P[P_SEED] + 300u);
    const int il = max(iu - 1, 0), ir = min(iu + 1, NU - 1), ivd = (iv + NV - 1) % NV, ivu = (iv + 1) % NV;
    const float lap = A0[yy * NU + il].x + A0[yy * NU + ir].x + A0[(j * NV + ivd) * NU + iu].x
                    + A0[(j * NV + ivu) * NU + iu].x - 4.f * a.x;
    const float dtf = P[P_FDT];
    const int ns = min(24, max(1, (int)ceilf(dtf * (1.f / 0.3f))));
    const float h = dtf / ns;
    float Ts = a.x, m = a.y, ch = a.z, W = a.w, ash = b.z;
    float racc = 0.f, gacc = 0.f, sacc = 0.f;
    const float rref = 0.5f * P[P_FK0];
    const float under = smooth(0.25f, -0.45f, n.y), tk4 = rad4(Tk);
    // An end burns from two sides, its face and its flank, and along the grain the heat and the gas travel easily:
    // within about a radius of the end the wood goes faster and the char has more air (timber's arris rounding:
    // a corner chars round to about the depth of the char).  So ends taper and round; they do not stay square.
    const float endf = __expf(-fminf(iu + 0.5f, NU - 0.5f - iu) * (1.f / NU) * G[6] / (0.7f * r0));
    // A patch standing proud of the next has that step as a face of its own in the fire (a pit's wall burns as
    // its floor does): as much more of it burns as that wall is to its own width.  It is what keeps a log's
    // surface a surface: one patch cannot burn to the heart beside one that has hardly begun (which left logs
    // slotted through and standing as thin plates: "part-drawn logs").
    float wall = 0.f;
    {
        const float4* row = A0 + (size_t)j * NV * NU;
        const float Ro = row[iv * NU + iu].y + row[iv * NU + iu].z;
        const float wv = (6.2831853f / NV) * fmaxf(r0 * Ro, 0.004f), wu = G[6] * (1.f / NU);
        const int vm = (iv + NV - 1) % NV, vp = (iv + 1) % NV;
        wall += fmaxf(Ro - (row[vm * NU + iu].y + row[vm * NU + iu].z), 0.f) * r0 / wv;
        wall += fmaxf(Ro - (row[vp * NU + iu].y + row[vp * NU + iu].z), 0.f) * r0 / wv;
        if (iu > 0) wall += fmaxf(Ro - (row[iv * NU + iu - 1].y + row[iv * NU + iu - 1].z), 0.f) * r0 / wu;
        if (iu < NU - 1) wall += fmaxf(Ro - (row[iv * NU + iu + 1].y + row[iv * NU + iu + 1].z), 0.f) * r0 / wu;
        wall = fminf(wall, 3.f);
    }
    const float flk = P[P_FSHED] * (0.33f / 2.0e-4f);             // flakes: so much again as burns in place
    float shed = 0.f;                                             // char gone to the bed this step (share of r0)
    for (int k = 0; k < ns && h > 0.f; ++k) {
        const float ci = P[P_FCMIN] + (1.f - P[P_FCMIN]) * __expf(-P[P_FCR] * ch * r0);
        float rate = m > 0.f ? P[P_FK0] * smooth(0.09f, 0.30f, Ts) * ci * gr * (1.f - W) * (1.f + 0.9f * endf) * (1.f + wall) : 0.f;   // m / s of wood
        rate = fminf(rate, m * r0 / h);
        // the char burns where it is hot and has air: less in still air, under ash, or behind the gas coming out
        const float Oe = fmaxf(c.w, 0.3f * enc) * (0.3f + 0.7f * smooth(0.05f, 0.8f, c.z)) * __expf(-ash * (1.f / 0.4f))
                       * (1.f - 0.7f * smooth(0.2f, 1.3f, rate / rref));
        const float ox = ch > 0.f ? smooth(0.26f, 0.48f, Ts) * fminf(Oe * (1.f + 0.9f * endf), 1.f) * (1.f + wall) : 0.f;
        const float rox = fminf(P[P_FKC] * ox, ch * r0 / h);
        // (burning char comes away in flakes too, more from a face that hangs than from one that lies)
        const float rfl = fminf(flk * (0.5f + 0.5f * under) * rox, fmaxf(ch * r0 / h - rox, 0.f));
        m = fmaxf(m - rate * h / r0, 0.f);
        ch = fmaxf(ch + (P[P_FKAP] * rate - rox - rfl) * h / r0, 0.f);
        shed += rfl * h / r0;
        // ash: what burnt char leaves; it drops from the underside, and a draught lifts it
        ash += h * (0.002f * ox * (1.f - ash) - ash * (0.05f * under + 0.02f * smooth(0.5f, 1.6f, c.z)));
        ash = fminf(fmaxf(ash, 0.f), 1.f);
        const float dW = W > 0.f ? fminf(P[P_FKW] * fmaxf(Ts - 0.02f, 0.f) * h, W) : 0.f;
        W -= dW;
        const float th4 = rad4(Ts);
        // (the gas on a surface that is giving off gas is its own, a little cooler than it: it takes little heat away)
        float dT = P[P_FBDRY] * (1.f - 0.9f * W) * (c.x - Ts) * (c.x > Ts ? 1.f : 0.3f) + P[P_FKR] * Er * (1.f - 0.6f * enc)
                 + P[P_FKX] * enc * (tk4 - th4) + (rox > 0.f ? P[P_FHOX] * ox : 0.f)
                 - P[P_FKE] * (1.f - enc) * (th4 - 0.00096f) + P[P_FCOND] * lap
                 - 0.012f * rate / rref;                         // (making the gas takes heat)
        Ts += h * dT;
        if (W > 0.02f) Ts = fminf(Ts, 0.075f + 0.3f * (1.f - W));       // water holds it near the boil
        Ts = fminf(fmaxf(Ts, 0.f), 0.95f);
        racc += rate; gacc += ox; sacc += dW;
    }
    if (ns > 0 && h > 0.f) {
        b.x = fminf(racc / (ns * rref), 2.5f); b.y = gacc / ns; b.w = sacc / dtf;
    }
    b.z = ash;
    // The patch's stage, and its block of char.  D = {stage, how well its block of char is held on (1..0), what it
    // has dropped (m, all told), where its surface stood when the picture was last traced (lf_fsum's)}.  Stages,
    // each once reached kept: 0 fresh, 1 scorched and drying, 2 giving off its gas (alight), 3 charred (the char
    // shrinks as it forms and cracks into blocks: from here a block can come away; sound wood cannot),
    // 4 the wood under it gone, the char burning away, 5 gone.
    float4 dd = D[i];
    {
        const float chm = ch * r0, gas = ns > 0 ? racc / (ns * rref) : 0.f, glow = ns > 0 ? gacc / ns : 0.f;
        float st = Ts > 0.07f ? 1.f : 0.f;
        if (gas > 0.15f) st = 2.f;
        if (chm > 0.004f) st = 3.f;
        if (m * r0 < 0.003f && ch > 0.f) st = 4.f;
        if ((m + ch) * r0 < 0.0025f) st = 5.f;
        dd.x = fmaxf(dd.x, st);
        if (dd.y <= 0.f && dd.x < 3.f) dd.y = 1.f;                 // (a slot's first use: every block held)
        if (chm > 0.004f && dtf > 0.f) {
            // A block is held by the char at its foot.  That burns where air gets down the cracks (the char
            // glowing), and the gas forced out under a thick char works it loose; each block holds as it will.
            const float hold = 0.5f + 1.5f * hash1((unsigned)i, 977u, (unsigned)P[P_SEED] + 5u);
            dd.y = fmaxf(dd.y - dtf * (glow * (1.f / 900.f) + smooth(0.5f, 1.6f, gas) * (1.f / 3000.f)) / hold, -1.f);
            // Loose, it falls: soon if it hangs, at once if its log has just been knocked (LX's second number over
            // 1.5); from a face that lies it goes when it will (it is burnt under, it slides), many minutes on.
            const float pf = LX[4 * j + 1] > 1.5f ? 1.f
                           : 1.f - __expf(-dtf * (1.f / 30.f) * (0.08f + 0.92f * smooth(0.6f, -0.1f, n.y)));
            if (dd.y <= 0.f && hash1((unsigned)i, 981u, (unsigned)P[P_FRAME]) < pf) {
                const float d = fminf(fmaxf(chm - 0.0012f, 0.f), 0.005f + 0.009f * hash1((unsigned)i, 978u, (unsigned)(P[P_TIME] * 7.f)));
                ch -= d / r0; shed += d / r0;
                dd.y = 1.f; dd.z += d;
                const float R1 = (m + ch) * r0 + d, R2 = (m + ch) * r0;
                atomicAdd(BIN + 2 * BW * BD + MAX_LOGS + j, 0.5f * (6.2831853f / NV) * (G[6] / NU) * (R1 * R1 - R2 * R2) * 1e6f);
            }
        } else if (chm <= 0.004f) dd.y = fmaxf(dd.y, 0.f);
    }
    if (shed > 0.f) {
        // what left the patch, as a volume of char (the ring it stood in), lands on the bed under it
        const float R2 = (m + ch) * r0, R1 = R2 + shed * r0;
        const float V = 0.5f * (6.2831853f / NV) * (G[6] / NU) * (R1 * R1 - R2 * R2);
        const float jx = hash1((unsigned)i, 979u, (unsigned)P[P_FRAME]) - 0.5f, jz = hash1((unsigned)i, 980u, (unsigned)P[P_FRAME]) - 0.5f;
        const int bx = min(max((int)((p.x - BEDX0) * (BW / BEDW) + 2.f * jx), 3), BW - 4);
        const int bz = min(max((int)((p.z - BEDZ0) * (BD / BEDD) + 2.f * jz), 3), BD - 4);
        atomicAdd(BIN + bz * BW + bx, V * (1.f / BEDCELL));
        atomicAdd(BIN + 2 * BW * BD + j, V * 1e6f);
    }
    A1[i] = make_float4(Ts, m, ch, W);
    B[i] = b; C[i] = c; D[i] = dd;
}

// the ember bed: char that has dropped from the logs, glowing where it is hot and has air, going to ash
extern "C" __global__
void lf_bed(const float4* __restrict__ b0, float4* __restrict__ b1, const float* __restrict__ LG,
            const float4* __restrict__ A, const float4* __restrict__ B, const float4* __restrict__ phi,
            const float* __restrict__ P, float* __restrict__ BIN)
{
    const int ix = blockIdx.x * blockDim.x + threadIdx.x, iz = blockIdx.y * blockDim.y + threadIdx.y;
    if (ix >= BW || iz >= BD) return;
    const int i = iz * BW + ix;
    const float x = BEDX0 + (ix + 0.5f) / BW * BEDW, z = BEDZ0 + (iz + 0.5f) / BD * BEDD;
    float4 s = b0[i];
    const float3 q = f3(x, 0.012f, z);
    float dk = 1e9f; int k = -1;
    for (int m = 0; m < MAX_LOGS; ++m) {
        if (LG[8 * m + 7] <= 0.f) continue;
        const float d = log_sdf(LG + 8 * m, q);
        if (d < dk) { dk = d; k = m; }
    }
    const float cover = k >= 0 ? 1.f - smooth(0.f, 0.06f, dk) : 0.f;
    const float win = smooth(0.f, 3.f, (float)min(ix, BW - 1 - ix)) * smooth(0.f, 3.f, (float)min(iz, BD - 1 - iz));
    float Tk = 0.f;
    if (cover > 0.f) {
        float u, v; float3 nn;
        log_uv(LG + 8 * k, q, &u, &v, &nn);
        Tk = fsamp(A, k, u, v).x;
    }
    // what has landed on it since its last step: the char that left the logs (lf_fuel: flakes, blocks) and the
    // pieces that went in whole (the host's).  All of it; nothing else is added to the bed's char.
    // A cell holds 8 layers at most: what would stand over that waits in the tray for room (none is thrown away).
    const float in = fminf(BIN[i], fmaxf(8.f - s.y, 0.f));
    BIN[i] -= in; BIN[BW * BD + i] += in;
    s.y += in;
    const int dj = (int)P[P_FDROPJ];                                 // a log that has just gone: what was left of it
    if (dj >= 0 && LG[8 * dj + 7] > 0.f) {
        const float dd = fminf(fminf(log_sdf(LG + 8 * dj, f3(x, 0.02f, z)), log_sdf(LG + 8 * dj, f3(x, 0.07f, z))),
                               log_sdf(LG + 8 * dj, f3(x, 0.13f, z)));
        const float fp = 1.f - smooth(0.f, 0.03f, dd);
        s.z *= 1.f - 0.5f * fp; s.x = fmaxf(s.x, 0.5f * fp);      // (fresh char over the ash: the char itself came by BIN)
    }
    const float lap = b0[iz * BW + max(ix - 1, 0)].x + b0[iz * BW + min(ix + 1, BW - 1)].x
                    + b0[max(iz - 1, 0) * BW + ix].x + b0[min(iz + 1, BD - 1) * BW + ix].x - 4.f * s.x;
    const float Er = flame_glow(phi, f3(x, 0.f, z), f3(0.f, 1.f, 0.f));
    const float dtf = P[P_FDT];
    const int ns = min(24, max(1, (int)ceilf(dtf * (1.f / 0.3f))));
    const float h = dtf / ns;
    float T = s.x, ch = s.y, ash = s.z, gacc = 0.f;
    const float tk4 = rad4(Tk);
    for (int n = 0; n < ns && h > 0.f; ++n) {
        // (a grate, FGRATE: its air comes up through the bars, so what lies on the embers chokes them less, and
        // their ash falls through and coats them less)
        const float Oe = (1.f - 0.55f * (1.f - 0.75f * P[P_FGRATE]) * cover)
                       * __expf(-ash * (1.f / (0.6f * (1.f + 1.5f * P[P_FGRATE])))) * smooth(0.f, 0.15f, ch);
        const float ox = smooth(0.26f, 0.48f, T) * Oe;
        const float rox = fminf(P[P_FKCB] * ox, ch / h);
        ch = fmaxf(ch - rox * h, 0.f);                              // (it only burns here: what lands came in above)
        // ash coats the embers as they burn, and sifts down between them
        ash = fminf(fmaxf(ash + h * (0.25f * rox + 0.0005f * ox * (1.f - ash) - 3.0e-4f * ash), 0.f), 1.f);
        const float th4 = rad4(T);
        const float dT = -0.5f * P[P_FBDRY] * T + P[P_FKR] * Er * (1.f - 0.6f * cover) + P[P_FKX] * cover * (tk4 - th4)
                       + (rox > 0.f ? 0.75f * P[P_FHOX] * ox : 0.f) - 0.6f * P[P_FKE] * (1.f - cover) * (th4 - 0.00096f)
                       + 4.f * P[P_FCOND] * lap;
        T = fminf(fmaxf(T + h * dT, 0.f), 0.95f);
        gacc += ox;
    }
    b1[i] = make_float4(T, ch, ash, ns > 0 && h > 0.f ? gacc / ns : s.w);
}

// what the logs are doing, for the slow decisions made on the host (read back about once a second): per log
// {wood left, char, heat, gas, glow, moisture, share of it burning, 0; then a place a crack jet could hiss from:
// score, x, y (m), slice, the way out x, y, 0, 0}; and last the bed: {heat, char, ash, glow}
// ... and each log's shape (out2, FS2 numbers a log): {0 the radius that holds all of it, 1 its girth where it is
// fullest (the mean round, of its fullest sections), 2 its mean girth, 3 the section where least still holds it
// (away from the ends), 4 what holds there (a radius: wood counts whole, char a quarter), 5 its girth there,
// 6 what holds on average, 7 how far any patch's surface has moved since the picture was last traced (m),
// 8 sections burnt away at its first end, 9 at its other, 10 wood left (cm3), 11 char on it (cm3), 12 char in
// blocks dropped since the last tick (cm3), 13 patches charred or further (share), 14 patches whose wood is gone,
// 15, 16 where the round that fits its fullest sections is centred, from the map's axis (m along e1, e2)}.
// mark: the picture is being traced now (each patch's surface is noted in D, for 7).
extern "C" __global__
void lf_fsum(const float4* __restrict__ A, const float4* __restrict__ B, const float* __restrict__ LG,
             const float4* __restrict__ bed, float* __restrict__ out, const float* __restrict__ P,
             float4* __restrict__ D, const float* __restrict__ LX, float* __restrict__ out2, float* __restrict__ BIN,
             const int mark)
{
    const int j = blockIdx.x * blockDim.x + threadIdx.x;
    if (j > MAX_LOGS) return;
    float* o = out + 16 * j;
    for (int k = 0; k < 16; ++k) o[k] = 0.f;
    if (j < MAX_LOGS) {
        float* o2 = out2 + FS2 * j;
        for (int k = 0; k < FS2; ++k) o2[k] = 0.f;
        const float r0 = LX[4 * j];
        if (LG[8 * j + 7] > 0.f && r0 > 0.f) {
            float sec[NU], hold[NU];
            float rb = 0.f, moved = 0.f, vw = 0.f, vc = 0.f, n3 = 0.f, n4 = 0.f;
            for (int iu = 0; iu < NU; ++iu) {
                float sr = 0.f, sh = 0.f;
                for (int iv = 0; iv < NV; ++iv) {
                    const int i = (j * NV + iv) * NU + iu;
                    const float4 a = A[i];
                    const float rho = r0 * (a.y + a.z);
                    sr += rho; sh += r0 * (a.y + 0.25f * a.z);
                    rb = fmaxf(rb, rho);
                    moved = fmaxf(moved, fabsf(rho - D[i].w));
                    if (mark) D[i].w = rho;
                    vw += a.y * a.y; vc += (a.y + a.z) * (a.y + a.z) - a.y * a.y;
                    if (D[i].x >= 3.f) n3 += 1.f;
                    if (D[i].x >= 4.f) n4 += 1.f;
                }
                sec[iu] = sr * (1.f / NV); hold[iu] = sh * (1.f / NV);
            }
            float mx = 0.f, mean = 0.f, hmean = 0.f;
            for (int iu = 0; iu < NU; ++iu) { mx = fmaxf(mx, sec[iu]); mean += sec[iu]; hmean += hold[iu]; }
            float full = 0.f, nf = 0.f, c1 = 0.f, c2 = 0.f;
            for (int iu = 0; iu < NU; ++iu) if (sec[iu] >= 0.85f * mx) {
                full += sec[iu]; nf += 1.f;
                for (int iv = 0; iv < NV; ++iv) {                  // (a round r + a cos(phi - phi0) is one shifted by a)
                    const float4 a = A[(j * NV + iv) * NU + iu];
                    const float ang = ((iv + 0.5f) / NV - 0.5f) * 6.2831853f;
                    c1 += r0 * (a.y + a.z) * cosf(ang); c2 += r0 * (a.y + a.z) * sinf(ang);
                }
            }
            const int e = NU / 6;
            int un = e; float hn = 1e9f;
            for (int iu = e; iu < NU - e; ++iu) {                  // (over three sections: one thin patch is not a neck)
                const float hh = (hold[iu - 1] + hold[iu] + hold[iu + 1]) * (1.f / 3.f);
                if (hh < hn) { hn = hh; un = iu; }
            }
            int g0 = 0, g1 = 0;
            while (g0 < NU / 2 && sec[g0] < 0.004f) ++g0;
            while (g1 < NU / 2 && sec[NU - 1 - g1] < 0.004f) ++g1;
            const float kv = 0.5f * (6.2831853f / NV) * (LG[8 * j + 6] / NU) * r0 * r0 * 1e6f;
            o2[0] = rb; o2[1] = nf > 0.f ? full / nf : 0.f; o2[2] = mean * (1.f / NU); o2[3] = (float)un; o2[4] = hn;
            o2[5] = (sec[un - 1] + sec[un] + sec[un + 1]) * (1.f / 3.f); o2[6] = hmean * (1.f / NU); o2[7] = moved;
            o2[8] = (float)g0; o2[9] = (float)g1; o2[10] = vw * kv; o2[11] = vc * kv;
            o2[12] = BIN[2 * BW * BD + MAX_LOGS + j]; o2[13] = n3 * (1.f / (NU * NV)); o2[14] = n4 * (1.f / (NU * NV));
            o2[15] = nf > 0.f ? c1 * (2.f / NV) / nf : 0.f; o2[16] = nf > 0.f ? c2 * (2.f / NV) / nf : 0.f;
        }
        BIN[2 * BW * BD + MAX_LOGS + j] = 0.f;
    }
    if (j == MAX_LOGS) {
        float s0 = 0.f, s1 = 0.f, s2 = 0.f, s3 = 0.f;
        for (int k = 0; k < BW * BD; ++k) { s0 += bed[k].x; s1 += bed[k].y; s2 += bed[k].z; s3 += bed[k].w; }
        const float q = 1.f / (BW * BD);
        o[0] = s0 * q; o[1] = s1 * q; o[2] = s2 * q; o[3] = s3 * q;
        return;
    }
    const float* G = LG + 8 * j;
    if (G[7] <= 0.f) return;
    float3 e1, e2; log_frame(G, &e1, &e2);
    const float3 w = f3(G[3], G[4], G[5]);
    float sm = 0.f, sc_ = 0.f, st = 0.f, sr = 0.f, sg = 0.f, sw = 0.f, nb = 0.f, best = 0.f;
    for (int iv = 0; iv < NV; ++iv) for (int iu = 0; iu < NU; ++iu) {
        const int i = (j * NV + iv) * NU + iu;
        const float4 a = A[i], b = B[i];
        sm += a.y; sc_ += a.z; st += a.x; sr += b.x; sg += b.y; sw += a.w;
        if (b.x > 0.3f) nb += 1.f;
        const float ang = ((iv + 0.5f) / NV - 0.5f) * 6.2831853f;
        const float3 n = add3(mul3(e1, cosf(ang)), mul3(e2, sinf(ang)));
        const float3 p = add3(add3(f3(G[0], G[1], G[2]), mul3(w, (iu + 0.5f) / NU * G[6])), mul3(n, G[7]));
        const int l = slice_of(p.z);
        const float dz = fabsf(p.z - zl_of(l));
        if (dz < 0.035f && n.y > -0.3f && p.y > 0.02f) {              // gas made hard under a char, by a slice
            const float s2 = b.x * smooth(0.02f, 0.10f, a.z) * (0.4f + hash1((unsigned)i, (unsigned)P[P_FRAME], 71u));
            if (s2 > best) { best = s2; o[8] = s2; o[9] = p.x; o[10] = p.y; o[11] = (float)l; o[12] = n.x; o[13] = n.y; }
        }
    }
    const float q = 1.f / (NU * NV);
    o[0] = sm * q; o[1] = sc_ * q; o[2] = st * q; o[3] = sr * q; o[4] = sg * q; o[5] = sw * q; o[6] = nb * q;
}

// A log's gas is its bark's.  The sheets are 7 cm apart and a log 6-15 cm thick, so one, two or three of them cut it,
// or one only grazes it (and a grazing sheet's band is a wide strip): left at that, what a log gives for its bark is
// luck, a quarter to twice what it should (the Victorian grate's small logs got 1.3 of the brick hearth's per m2,
// and its flames stood as tall on half the fuel; a log that landed between sheets gave next to nothing).  lf_bark
// adds up the band each log is given, every frame (at every other cell each way, as a whole number so the sum is
// the same in any order: the same fire every run); bark_gain is what its bark would get were it cut evenly, bark
// area x (the band's width / the sheets' spacing), over that.  Not past 2.5: a log no sheet comes near has no
// flame to give, whatever its bark.
#define BARK_Q 256.f
// A sheet stands for a slab of the fire as thick as the sheets are apart: the wood in it is whatever of a log lies
// in that slab, seen flat (its silhouette there), not only the cut at the sheet's own depth.  The log's distance
// from p through the slab (five depths across it), and the depth it is nearest at.  With only the cut, a log cut
// off its middle let its gas out round a strip narrower than the log looks: a flame's base and the char's blue
// line were drawn across its face, and the strip's ends stood as blue uprights (owner, 22 Dec: "you'd never see
// flames IN FRONT of a log like that").  Far from the log it is the plain distance less half a slab (never over).
// The first and last sheets take what lies beyond them as well (three half slabs further: a log laid in front of
// the last sheet had no sheet at all).  slab_in: how much of a spot of bark at depth zb is sheet l's (each spot
// is one sheet's, so no sheet lets a log's gas out in front of that log's face, or behind its back).
__device__ __forceinline__ float slab_sdf(const float* __restrict__ G, const float3 p, const int l, float* zs)
{
    const float hz = 0.5f * (zl_of(1) - zl_of(0));
    const bool lo = l == 0, hi = l == NL - 1;
    float d = log_sdf(G, p); *zs = p.z;
    if (d > ((lo || hi) ? 4.f : 1.f) * hz + 0.08f * DOMW) return d - hz;
    const float off[10] = {-1.f, -0.5f, 0.5f, 1.f, -2.f, -3.f, -4.f, 2.f, 3.f, 4.f};
    for (int k = 0; k < 10; ++k) {
        if ((k >= 4 && k < 7 && !lo) || (k >= 7 && !hi)) continue;
        const float z = p.z + hz * off[k];
        const float dk = log_sdf(G, f3(p.x, p.y, z));
        if (dk < d) { d = dk; *zs = z; }
    }
    return d;
}
__device__ __forceinline__ float slab_in(const int l, const float zb)
{
    const float hz = 0.5f * (zl_of(1) - zl_of(0)), e = 0.006f * DOMW, dz = zb - zl_of(l);
    const float a = l == 0 ? 1.f : smooth(-hz - e, -hz + e, dz);
    const float b = l == NL - 1 ? 1.f : 1.f - smooth(hz - e, hz + e, dz);
    return a * b;
}
// An underside with air under it lets its gas out where it is made: over the embers it is the hottest of the log
// and makes the most, and the flame starts there and climbs round the log (owner, 22 Dec: "it's the underside
// that gets hot and then the flames wrap around them").  One lying on the floor, or on another log, has no room
// to: only FUNDER of it leaves there, and the rest at the sides (lf_bark counts this, so no gas is lost by it).
// ps: the cell, at the depth of its slab the log is nearest at; n, d: the log's normal and distance there.
// The underside of a log at the point of its axis nearest p (for one lying more or less level: what it rests on is
// under there).
__device__ __forceinline__ float3 log_low(const float* __restrict__ G, const float3 p)
{
    const float t = fminf(fmaxf((p.x - G[0]) * G[3] + (p.y - G[1]) * G[4] + (p.z - G[2]) * G[5], 0.f), G[6]);
    return f3(G[0] + t * G[3], G[1] + t * G[4] - G[7], G[2] + t * G[5]);
}
__device__ __forceinline__ float under_up(const float* __restrict__ P, const float* __restrict__ LG, const int jm,
                                          const float3 ps, const float3 n, const float d)
{
    float up = P[P_FUNDER] + (1.f - P[P_FUNDER]) * smooth(-0.5f, 0.45f, n.y);
    if (up < 1.f) {
        float d2 = 1e9f;
        for (int j = 0; j < MAX_LOGS; ++j)
            if (j != jm && LG[8 * j + 7] > 0.f) d2 = fminf(d2, log_sdf(LG + 8 * j, ps));
        const float3 foot = sub3(ps, mul3(n, d));                    // (the bark this cell's gas is from)
        up += (1.f - up) * smooth(0.02f, 0.05f, foot.y) * smooth(0.012f, 0.035f, d2);
    }
    return up;
}
// One log's share: what its bark would get were it cut evenly, over what the sheets give it (lf_bark's sum, the
// underside's throttle in it).  BARK_REF is the level: the brick hearth as laid lets out what it did before.
#define BARK_REF 0.745f
__device__ __forceinline__ float bark_one(const float* __restrict__ G, const int acc, float* bark)
{
    const float s = DOMW, cell = DOMW / GW;                       // (the brick hearth's box is a metre wide)
    *bark = 6.2831853f * G[7] * (G[6] + G[7]);                    // round it, and its two ends
    const float even = *bark * (0.5f * 1.7724539f * 0.009f * s) / (zl_of(1) - zl_of(0)) / (cell * cell);
    return acc > 0 ? BARK_REF * even * BARK_Q / (float)acc : 0.f;
}
// ... and the pile's: a log is held to 4 times what the sheets give it (one packed in among others has a few open
// cells, and all its gas through them is a jet); what that keeps back, and the gas of a log with no open edge at
// all, leaves through the rest of the pile, by bark (at most half as much again).
__device__ __forceinline__ float bark_gain(const float* __restrict__ LG, const float* __restrict__ P, const int jm)
{
    float tot = 0.f, got = 0.f, gm = 1.f;
    for (int j = 0; j < MAX_LOGS; ++j) {
        if (LG[8 * j + 7] <= 0.f) continue;
        float bark;
        const float g = bark_one(LG + 8 * j, *(const int*)(P + P_BARK + j), &bark);
        tot += bark;
        if (g <= 0.f) continue;
        const float gl = fminf(fmaxf(g, 0.4f), 4.f);
        got += bark * gl / g;
        if (j == jm) gm = gl;
    }
    if (got <= 0.f) return 1.f;                                   // (before the first sums: as it was)
    return gm * fminf(tot / got, 1.5f);
}
#ifdef LF_OPEN_FRONT
// A register grate (fire.open_front): its sheets stand 2 cm further forward, and the front one is the air between
// the front log and the bars.  A log lying wholly behind that sheet is not wood there: its face is seen through
// that air, and the flames that climb the face rise in it (owner, 22 Dec: "victorian fire as it loads shows no
// flames licking around the front of the fuel---why?").  Its outline's gas leaves as on any sheet (slab_sdf: the
// top and the ends, as lf_bark counts them); the face's own gas, which no sheet let out, leaves there as well.  A
// sheet that cuts a log takes its whole outline still (no strip across its face).  1: open.
__device__ __forceinline__ float front_open(const float* __restrict__ G, const int l)
{
    if (l != NL - 1) return 0.f;
    const float zf = fmaxf(G[2], G[2] + G[6] * G[5]) + G[7] * sqrtf(fmaxf(1.f - G[5] * G[5], 0.f));
    return smooth(0.002f, 0.008f, zl_of(l) - zf);
}
// The face's gas: from its foot most (over the embers and against the air in front: hot, and its gas climbs the
// face; the face itself looks at the room and is cool), and from spots, fewer and richer than along an outline:
// spread over the face it burns lean where it leaves, an even blue film over the log; from a fifth of it, as
// yellow tongues (vnoise: 0.202 of it over 0.66..0.74).  Its band is measured in the sheet (the sheet stands off
// the face: the gap is not distance from the wood).
#define FACE_VENT(n3) (4.96f * smooth(0.66f, 0.74f, (n3)))
// How much of it: at all of it the face's flames stood as a wall of yellow over the log; at a third they are
// tongues with the log dark between them, and the fire holds its size for the hour (long_burn).
#define FACE_GAS 0.3f    // (0.5 drew the Victorian's front log off the main flame and it died at 40 min: gate.py)
#endif
extern "C" __global__
void lf_bark(float* __restrict__ P, const float* __restrict__ LG)
{
    const int hx = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (hx >= GW / 2 || yy >= (GH / 2) * NL) return;
    const int l = yy / (GH / 2), hy = yy - l * (GH / 2);
    const float sc = DOMW;
    const float3 p = f3(DOMX0 + (2 * hx + 1.f) / GW * DOMW, (1.f - (2 * hy + 1.f) / GH) * DOMH, zl_of(l));
    float d = 1e9f, zm = p.z; int jm = -1;
    for (int j = 0; j < MAX_LOGS; ++j) {
        if (LG[8 * j + 7] <= 0.f) continue;
        float zj;
        const float dj = slab_sdf(LG + 8 * j, p, l, &zj);
        if (dj < d) { jm = j; d = dj; zm = zj; }
    }
    if (jm < 0 || d <= 0.f || d >= 0.03f * sc) return;
    const float bd = d / (0.009f * sc);
    float u, v; float3 n;
    log_uv(LG + 8 * jm, f3(p.x, p.y, zm), &u, &v, &n);
    const float gz = sqrtf(fmaxf(1.f - n.z * n.z, 0.f)) * slab_in(l, zm - n.z * d)    // (as lf_src weighs it)
                   * under_up(P, LG, jm, f3(p.x, p.y, zm), n, d);
    atomicAdd((int*)(P + P_BARK + jm), (int)(4.f * BARK_Q * gz * __expf(-bd * bd) + 0.5f));
}

// Where each slice's fuel comes from now: just outside the surface of every log section it cuts, as much as that
// patch of the log is giving off, the wood's gas and the glowing char's.  geo = {fuel gas, distance from the pile
// in scalar cells}; gsm, for the gas, the smoke and the flames' colour = {smoke: gas given off where nothing is
// alight to burn it, steam, the surface's heat there (Ts), how much of the fuel gas here is the char's (0..1: it
// burns blue, with no soot; the rest is the wood's)}; the bed likewise along the floor.
extern "C" __global__
void lf_src(float2* __restrict__ geo, float4* __restrict__ gsm, const float* __restrict__ LG,
            const float4* __restrict__ A, const float4* __restrict__ B, const float4* __restrict__ C,
            const float4* __restrict__ bed, const float* __restrict__ P)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= GW || yy >= GH * NL) return;
    const int l = yy / GH, y = yy - l * GH;
    const float z = zl_of(l);
    const float3 p = f3(DOMX0 + (x + 0.5f) / GW * DOMW, (1.f - (y + 0.5f) / GH) * DOMH, z);
    float d = 1e9f, zm = z; int jm = -1;
#ifdef LF_OPEN_FRONT
    float dO = 1e9f; int jo = -1;                                    // (the same, with the open front's air: front_open)
#endif
    for (int j = 0; j < MAX_LOGS; ++j) {
        if (LG[8 * j + 7] <= 0.f) continue;
        float zj;
        const float dj = slab_sdf(LG + 8 * j, p, l, &zj);            // (the log as this sheet's slab has it)
        if (dj < d) { d = dj; jm = j; zm = zj; }
#ifdef LF_OPEN_FRONT
        const float op = front_open(LG + 8 * j, l);
        const float djo = op > 0.f ? dj + op * (log_sdf(LG + 8 * j, p) - dj) : dj;
        if (djo < dO) { dO = djo; jo = j; }
#endif
    }
    const float3 ps = f3(p.x, p.y, zm);                              // (where in the slab the log is nearest)
    float w = 0.f, wc = 0.f, stack_hot = 0.f;
    float4 sm = make_float4(0.f, 0.f, 0.f, 0.f);
    if (jm >= 0 && d > 0.f && d < 0.03f) {
        float u, v; float3 n;
        log_uv(LG + 8 * jm, ps, &u, &v, &n);
        const float4 a = fsamp(A, jm, u, v), b = fsamp(B, jm, u, v), c = fsamp(C, jm, u, v);
        const float bd = d * (1.f / 0.009f), band = __expf(-bd * bd);
        // An underside with air under it lets its gas out where it is made: over the embers it is the hottest of
        // the log and makes the most, and the flame starts there and climbs round the log (owner, 22 Dec: "it's the
        // underside that gets hot and then the flames wrap around them").  One lying on the floor, or on another
        // log, has no room to: that gas comes out at the sides, and only FUNDER of it here.
        const float up = under_up(P, LG, jm, ps, n, d);              // (the underside's rule)
        // ... and from spots (cracks, ends, where the char has opened): a tongue from each, dark between; given
        // off evenly it comes up as a curtain and draws as a slab (owner, 21 Dec: "MUCH too block colour")
        const float n3 = vnoise((p.x - DOMX0) * P[P_VENTX] + 11.3f * l, P[P_TIME] * 0.27f + 1.7f * l,
                                (unsigned)P[P_SEED] + 131u * l + 13u);
        w = band * up * b.x * P[P_FVIG] * (1.f - P[P_VENT] + P[P_VENT] * 2.4f * smooth(0.50f, 0.60f, n3));
        wc = band * b.y * P[P_FCOG];
        {   // ... and of the log's whole bark, however the sheets happen to cut it (lf_bark)
            const float nb = bark_gain(LG, P, jm);
            const float gz = sqrtf(fmaxf(1.f - n.z * n.z, 0.f))      // (how squarely this sheet meets the bark,
                           * slab_in(l, zm - n.z * d);               //  and only the bark that is in its slab)
            w *= nb * gz; wc *= nb * gz;
            // A stack (logs lying on each other, as they do on bars).  Where another log lies on this one (within
            // 2 cm), its top gives nothing: that gas goes up through the stack, and leaves over the top and
            // shoulders of the log on top, with the gas of the one under that, as hot as the bark it came from.
            const float sh = smooth(0.3f, 0.6f, n.y);
            if (sh > 0.f) {
                const float nearg = 0.02f * DOMW;
                const float3 foot = sub3(ps, mul3(n, d));
                bool lain = false;
                for (int k = 0; k < MAX_LOGS && !lain; ++k) {
                    if (k == jm || LG[8 * k + 7] <= 0.f) continue;
                    const float3 lo = log_low(LG + 8 * k, foot);
                    lain = lo.y > foot.y - 0.5f * nearg && log_sdf(LG + 8 * jm, lo) < nearg;
                }
                if (lain) w *= 1.f - sh;
                else {
                    const float3 lm = log_low(LG + 8 * jm, foot);
                    float rise = 0.f, hot = 0.f;
                    for (int k = 0; k < MAX_LOGS; ++k) {
                        if (k == jm || LG[8 * k + 7] <= 0.f || log_sdf(LG + 8 * k, lm) >= nearg) continue;
                        float u2, v2; float3 n2;
                        log_uv(LG + 8 * k, lm, &u2, &v2, &n2);
                        if (n2.y < 0.3f) continue;                   // (k is under this log there, not beside it)
                        rise += fsamp(B, k, u2, v2).x; hot = fmaxf(hot, fsamp(A, k, u2, v2).x);
                        const float3 lk = log_low(LG + 8 * k, lm);
                        for (int q = 0; q < MAX_LOGS; ++q) {         // ... and the one under that
                            if (q == jm || q == k || LG[8 * q + 7] <= 0.f || log_sdf(LG + 8 * q, lk) >= nearg) continue;
                            float u3, v3; float3 n3b;
                            log_uv(LG + 8 * q, lk, &u3, &v3, &n3b);
                            if (n3b.y < 0.3f) continue;
                            rise += fsamp(B, q, u3, v3).x; hot = fmaxf(hot, fsamp(A, q, u3, v3).x);
                        }
                    }
                    if (rise > 0.f) {
                        w += band * sh * rise * P[P_FVIG] * (1.f - P[P_VENT] + P[P_VENT] * 2.4f * smooth(0.50f, 0.60f, n3)) * nb * gz;
                        stack_hot = hot;
                    }
                }
            }
        }
        sm = make_float4(band * b.x * (1.f - smooth(0.22f, 0.45f, c.x)), band * b.w, fmaxf(a.x, stack_hot), 0.f);
    }
#ifdef LF_OPEN_FRONT
    const float op = jo >= 0 ? front_open(LG + 8 * jo, l) : 0.f;
    // (out to 6 cm: dO counts the gap to the face as well, which is up to 3 cm as the pile lands and more as the log
    // burns back; what of the face is this sheet's is slab_in's to say, and the band is measured in the sheet)
    if (op > 0.f && dO > 0.f && dO < 0.06f * DOMW) {                 // a face before the sheet: its own gas
        float u, v; float3 n;
        log_uv(LG + 8 * jo, p, &u, &v, &n);
        const float4 a = fsamp(A, jo, u, v), b = fsamp(B, jo, u, v), c = fsamp(C, jo, u, v);
        const float bd = dO * sqrtf(fmaxf(1.f - n.z * n.z, 0.f)) * (1.f / (0.009f * DOMW)), band = __expf(-bd * bd);
        float up = under_up(P, LG, jo, p, n, dO);
        up += (1.f - up) * fmaxf(n.z, 0.f);                          // (its foot has the air in front to let it out)
        const float n3 = vnoise((p.x - DOMX0) * P[P_VENTX] + 11.3f * l, P[P_TIME] * 0.27f + 1.7f * l,
                                (unsigned)P[P_SEED] + 131u * l + 13u);
        const float f = op * band * fmaxf(n.z, 0.f) * (0.3f + 0.7f * smooth(0.3f, -0.5f, n.y)) * slab_in(l, p.z - n.z * dO)
                      * FACE_VENT(n3) * FACE_GAS;
        const float nb = bark_gain(LG, P, jo);
        w += f * up * b.x * P[P_FVIG] * nb; wc += f * b.y * P[P_FCOG] * nb;
        sm.x += f * b.x * (1.f - smooth(0.22f, 0.45f, c.x)); sm.y += f * b.w; sm.z = fmaxf(sm.z, a.x);
    }
    d = dO;                                                          // (the open front is air)
#endif
    if (p.y < 0.03f && d > 0.f) {                                 // the bed: its lumps stand a few cm deep
        const float4 bs = bsamp(bed, p.x, z);
        const float bw = (1.f - smooth(0.012f, 0.03f, p.y)) * smooth(0.f, 0.02f, d);
        const float wb = P[P_FCOG] * P[P_FBEDG] * bs.w * bw;        // (embers glow and heat: their own flame is small)
        if (wb > wc) { wc = wb; sm.z = fmaxf(sm.z, bs.x); }
    }
    geo[yy * GW + x] = make_float2(w + wc, d * (GW / DOMW));
    sm.w = wc / (w + wc + 1e-6f);
    gsm[yy * GW + x] = sm;
}

__device__ void voro(float x, float y, unsigned seed, float* f1, float* f2, float* id, float* ox, float* oy)
{
    const float fx = floorf(x), fy = floorf(y);
    float a = 1e9f, b = 1e9f, cid = 0.f, bx = 0.f, by = 0.f;
    for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        const int ix = (int)fx + i, iy = (int)fy + j;
        const float px = ix + hash1(ix, iy, seed), py = iy + hash1(ix, iy, seed + 1u);
        const float ex = px - x, ey = py - y, d = ex * ex + ey * ey;
        if (d < a) { b = a; a = d; cid = hash1(ix, iy, seed + 2u); bx = ex; by = ey; }
        else if (d < b) b = d;
    }
    *f1 = sqrtf(a); *f2 = sqrtf(b); *id = cid; *ox = bx; *oy = by;
}

// ------------------------------------------------------------------ the fireplace (style): begin
// FP = CP + FP_AT: the place the fire is laid in, as numbers (FIREPLACES on the host side is where they come from,
// and _FP names them).  KIND 0 is the plain brick hearth, drawn as it always was (none of this runs).  Otherwise a
// fireplace is three stations from front to back, each a half width at a depth: the front of the surround (Z2: an
// opening W2 to each side and H2 high, its head arched by R2), an inner plate (Z1: a register's or a canopy's
// opening, W1, H1, R1; H1 huge = none), the fireback (Z0, W0); the cheeks run between them.  W2 huge = no
// surround at all (open ground).  The fire lies on the plane y = 0; the hearth is at FY, below it when the fire
// is in a grate (then y = 0 is only the grate's floor: |x| < BEDW, BEDZ0 < z < BEDZ1).  Ironwork and stones are a
// short list of pieces at FP_BOX: {centre 3, half sizes 3, material, shape: 0 box, 1 2 3 a round bar along x y z
// (half length on that axis, radius the next number), 4 a rounded lump, 5 a column's shaft (upright, tapering:
// its radius at the foot, half its length, its radius at the top), 6 a plate standing across with upright slots
// cut through it (an ash-pan cover's)}.  The shape's number carries what is carved on the piece, x 10 (fp_carve);
// for a slotted plate, its slots: their pitch in mm x 100 + their width in mm.
// The hanging fireplace's body (piece shape 8; owner, 23 Dec: "a modern hanging fireplace"): black steel turned
// about an upright axis through (B0, B2): a lens (an ellipsoid of revolution, its middle at B1, radius B3, half
// height B4) and a flare that leaves it without a crease and becomes the flue (radius B5) without one, upright where
// it does (a hyperboloid's lower half: the flare's height and waist are solved from the lens's slope at the join,
// HANG_RJ x B3 out).  Each is r^2 = c0 + c1 y + c2 y^2, so a ray meets it in a quadratic.  Its mouth, round the
// front: HANG_PHI each side of +z, from a sill HANG_YLO x B4 under the lens's middle, HANG_H x B4 high at the
// middle, its ends closing as cos^HANG_P.  Inside, the plane the fire lies on (y = 0) is its floor: the bed (fp_place,
// FP_BEDR) is drawn there, and it stops light.  The flue above the waist is a plain bar of its own.  (HANG_RJ is
// also in _hang_pieces.)
#define HANG_RJ 0.832f
#define HANG_PHI 1.396f
#define HANG_YLO -0.40f
#define HANG_H 1.48f
#define HANG_P 0.5f
#define HANG_YAW -0.40f        // (the mouth faces this far round from the camera, to its left: the entry's "feed")
__device__ __forceinline__ bool hang_mouth(const float x, const float y, const float z, const float Bl) {
    const float cy = cosf(HANG_YAW), sy = sinf(HANG_YAW);
    const float zr = x * sy + z * cy, xr = x * cy - z * sy;     // (round to the way it faces)
    if (zr <= 0.f) return false;
    const float phi = fabsf(atan2f(xr, zr));
    if (phi >= HANG_PHI) return false;
    const float ylo = HANG_YLO * Bl;
    return y > ylo && y < ylo + HANG_H * Bl * __powf(fmaxf(cosf(1.5707963f * phi / HANG_PHI), 0.f), HANG_P);
}
__device__ bool fp_hang_hit(const float* __restrict__ B, const float3 o, const float3 d, const float tmax,
                            float* tt, float3* nn)
{
    const float A = B[3], Bl = B[4], a = B[5];
    const float ox = o.x - B[0], oy = o.y - B[1], oz = o.z - B[2];
    const float rj = HANG_RJ * A, yj = Bl * sqrtf(1.f - HANG_RJ * HANG_RJ);
    const float S = A * A * yj / (Bl * Bl), D = (rj * rj - a * a) / S, k2 = S / D, y0 = yj + D, q = A * A / (Bl * Bl);
    const float sc[2][5] = {{A * A, 0.f, -q, -Bl, yj}, {a * a + k2 * y0 * y0, -2.f * k2 * y0, k2, yj, y0}};
    float best = tmax;
    float3 bn = f3(0.f, 1.f, 0.f);
    bool hit = false;
    #pragma unroll
    for (int s = 0; s < 2; ++s) {
        const float c0 = sc[s][0], c1 = sc[s][1], c2 = sc[s][2];
        const float Aq = d.x * d.x + d.z * d.z - c2 * d.y * d.y;
        const float Bq = ox * d.x + oz * d.z - 0.5f * c1 * d.y - c2 * oy * d.y;
        const float Cq = ox * ox + oz * oz - c0 - c1 * oy - c2 * oy * oy;
        const float disc = Bq * Bq - Aq * Cq;
        if (disc < 0.f || fabsf(Aq) < 1e-12f) continue;
        const float sq = sqrtf(disc);
        #pragma unroll
        for (int k = 0; k < 2; ++k) {
            const float t = (-Bq + (k == 0 ? -sq : sq)) / Aq;
            if (t <= 1e-4f || t >= best) continue;
            const float y = oy + t * d.y;
            if (y < sc[s][3] || y > sc[s][4]) continue;
            const float x = ox + t * d.x, z = oz + t * d.z;
            if (hang_mouth(x, y, z, Bl)) continue;
            best = t; hit = true; bn = f3(x, -(0.5f * c1 + c2 * y), z);
        }
    }
    if (fabsf(d.y) > 1e-9f) {                                    // its floor, under the fire
        const float yf = -B[1], t = (yf - oy) / d.y;
        if (t > 1e-4f && t < best) {
            const float x = ox + t * d.x, z = oz + t * d.z;
            if (x * x + z * z < A * A * (1.f - yf * yf / (Bl * Bl))) { best = t; hit = true; bn = f3(0.f, d.y < 0.f ? 1.f : -1.f, 0.f); }
        }
    }
    if (!hit) return false;
    bn = norm3(bn);
    if (dot3(bn, d) > 0.f) bn = mul3(bn, -1.f);
    *tt = best; *nn = bn;
    return true;
}
// Is p inside the hanging body (piece shape 8)?
__device__ bool hang_inside(const float* __restrict__ B, const float3 p)
{
    const float A = B[3], Bl = B[4], a = B[5], x = p.x - B[0], y = p.y - B[1], z = p.z - B[2];
    const float rj = HANG_RJ * A, yj = Bl * sqrtf(1.f - HANG_RJ * HANG_RJ);
    const float S = A * A * yj / (Bl * Bl), D = (rj * rj - a * a) / S, k2 = S / D, y0 = yj + D;
    if (y < -Bl || y > y0) return false;
    const float r2 = y <= yj ? A * A * (1.f - y * y / (Bl * Bl)) : a * a + k2 * (y - y0) * (y - y0);
    return x * x + z * z < r2;
}
__device__ bool fp_piece_hit(const float* __restrict__ B, const float3 o, const float3 d, const float tmax,
                             float* tt, float3* nn)
{
    const int shape = (int)B[7] % 10;
    if (shape == 9 || shape == 7) return false;                  // (sooty glass: the camera's own test, in the pieces' hook;
                                                                 // a clip box: not a thing at all)
    if (shape == 8) return fp_hang_hit(B, o, d, tmax, tt, nn);   // (the hanging fireplace's body)
    const float oc[3] = {o.x - B[0], o.y - B[1], o.z - B[2]}, dv[3] = {d.x, d.y, d.z};
    if (shape == 5) {                                            // a tapering shaft (its ends are in its base and capital)
        const float hl = B[4], k = (B[5] - B[3]) / (2.f * hl), rr = 0.5f * (B[3] + B[5]) + k * oc[1];
        const float a = dv[0] * dv[0] + dv[2] * dv[2] - k * k * dv[1] * dv[1], b = oc[0] * dv[0] + oc[2] * dv[2] - k * dv[1] * rr;
        const float c = oc[0] * oc[0] + oc[2] * oc[2] - rr * rr, disc = b * b - a * c;
        if (disc < 0.f || a < 1e-12f) return false;
        const float t = (-b - sqrtf(disc)) / a, sy = oc[1] + t * dv[1];
        if (t <= 1e-4f || t >= tmax || fabsf(sy) > hl) return false;
        *tt = t; *nn = norm3(f3(oc[0] + t * dv[0], -k * (rr + k * t * dv[1]), oc[2] + t * dv[2]));
        return true;
    }
    if (shape >= 1 && shape <= 3) {                              // a round bar with flat ends
        const int i = shape - 1, j = (i + 1) % 3, k = (i + 2) % 3;
        const float hl = B[3 + i], r = B[3 + j];
        const float a = dv[j] * dv[j] + dv[k] * dv[k], b = oc[j] * dv[j] + oc[k] * dv[k];
        const float c = oc[j] * oc[j] + oc[k] * oc[k] - r * r, disc = b * b - a * c;
        if (disc < 0.f || a < 1e-12f) return false;
        float t = (-b - sqrtf(disc)) / a;
        const float s = oc[i] + t * dv[i];
        float nv[3] = {0.f, 0.f, 0.f};
        if (fabsf(s) <= hl) {
            if (t <= 1e-4f || t >= tmax) return false;
            nv[j] = (oc[j] + t * dv[j]) / r; nv[k] = (oc[k] + t * dv[k]) / r;
        } else {
            if (fabsf(dv[i]) < 1e-9f) return false;
            const float se = s < 0.f ? -hl : hl;
            t = (se - oc[i]) / dv[i];
            if (t <= 1e-4f || t >= tmax) return false;
            const float pj = oc[j] + t * dv[j], pk = oc[k] + t * dv[k];
            if (pj * pj + pk * pk > r * r) return false;
            nv[i] = s < 0.f ? -1.f : 1.f;
        }
        *tt = t; *nn = f3(nv[0], nv[1], nv[2]);
        return true;
    }
    if (shape == 4) {                                            // a rounded lump
        const float ix = 1.f / B[3], iy = 1.f / B[4], iz = 1.f / B[5];
        const float3 dd = f3(dv[0] * ix, dv[1] * iy, dv[2] * iz), oo = f3(oc[0] * ix, oc[1] * iy, oc[2] * iz);
        const float a = dot3(dd, dd), b = dot3(oo, dd), c = dot3(oo, oo) - 1.f, disc = b * b - a * c;
        if (disc <= 0.f || a < 1e-12f) return false;
        const float t = (-b - sqrtf(disc)) / a;
        if (t <= 1e-4f || t >= tmax) return false;
        *tt = t; *nn = norm3(f3((oo.x + t * dd.x) * ix, (oo.y + t * dd.y) * iy, (oo.z + t * dd.z) * iz));
        return true;
    }
    float t0 = -1e9f, t1 = 1e9f; int ax = 0;                     // a box
    for (int i = 0; i < 3; ++i) {
        if (fabsf(dv[i]) < 1e-9f) { if (fabsf(oc[i]) > B[3 + i]) return false; continue; }
        const float inv = 1.f / dv[i];
        float ta = (-B[3 + i] - oc[i]) * inv, tb = (B[3 + i] - oc[i]) * inv;
        if (ta > tb) { const float sw = ta; ta = tb; tb = sw; }
        if (ta > t0) { t0 = ta; ax = i; }
        t1 = fminf(t1, tb);
    }
    if (t0 > t1 || t0 <= 1e-4f || t0 >= tmax) return false;
    if (shape == 6) {                                            // through a slot (in at it and out at it): no plate there
        const int sc = (int)B[7];
        const float pch = 0.001f * (sc / 1000), slot = 0.001f * ((sc / 10) % 100);
        const float xa = (oc[0] + t0 * dv[0]) / pch, xb = (oc[0] + t1 * dv[0]) / pch;
        const float ia = floorf(xa + 0.5f), ib = floorf(xb + 0.5f);
        if (ia == ib && fabsf(xa - ia) * pch < 0.5f * slot && fabsf(xb - ib) * pch < 0.5f * slot
            && fabsf(oc[1] + t0 * dv[1]) < B[4] - 0.014f && fabsf(oc[1] + t1 * dv[1]) < B[4] - 0.014f) return false;
    }
    const float sg = dv[ax] > 0.f ? -1.f : 1.f;
    *tt = t0; *nn = f3(ax == 0 ? sg : 0.f, ax == 1 ? sg : 0.f, ax == 2 ? sg : 0.f);
    return true;
}
// is (x, y) in an opening w to each side whose head is h high at the middle, arched by r (0: a flat lintel)?
__device__ __forceinline__ bool fp_open(const float x, const float y, const float w, const float h, const float r) {
    if (fabsf(x) >= w) return false;
    if (r > 1e-4f) { const float R = (w * w + r * r) / (2.f * r); return y < h - R + sqrtf(fmaxf(R * R - x * x, 0.f)); }
    return y < h;
}
// blocks bw x bh laid breaking joint: how far (m) from the nearest joint, which block, and which way its middle lies
__device__ __forceinline__ float fp_bond(const float a, const float b, const float bw, const float bh, const float lap,
                                         const unsigned seed, float* id, float* sa, float* sb) {
    const float row = floorf(b / bh);
    const float av = a / bw + (((int)row) & 1) * lap, bv = b / bh;
    const float fa = av - floorf(av), fb = bv - floorf(bv);
    *id = hash1((int)floorf(av), (int)row, seed);
    *sa = fa < 0.5f ? 1.f : -1.f; *sb = fb < 0.5f ? 1.f : -1.f;
    return fminf(fminf(fa, 1.f - fa) * bw, fminf(fb, 1.f - fb) * bh);
}
// a pressed tile's relief: a boss, eight petals round it, a ring (px, py from its middle, in tiles)
__device__ __forceinline__ float fp_tile_h(const float px, const float py) {
    const float rr = sqrtf(px * px + py * py), pet = 0.5f + 0.5f * cosf(8.f * atan2f(py, px));
    return smooth(0.11f, 0.07f, rr) + 0.7f * smooth(0.03f, 0.f, fabsf(rr - 0.39f))
         + 0.6f * pet * smooth(0.04f, 0.f, fabsf(rr - 0.23f) - 0.07f);
}
// Carving: how far (m) what is cut on a face stands out of it, by kind; (a, b) from the face's middle, along and
// up, A and B its half sizes.  1 a frieze's upright flutes, 2 a patera (a boss, twelve petals, a bead round them),
// 3 a tablet (an oval patera, a swag of husks each side, a raised border), 4 dentils, 5 6 a volute's scroll (each
// hand), 7 eggs and darts, 10 a sunk panel, 11 an ogee, 12 an ovolo, 13 an architrave (two faces and an ogee),
// 14 a corona under its ogee.
__device__ float fp_relief(const int kind, const float a, const float b, const float A, const float B)
{
    const float t = fminf(fmaxf((b + B) / (2.f * B), 0.f), 1.f);
    if (kind == 1) {
        const float m = 0.014f, n = fmaxf(floorf(2.f * (A - m) / 0.021f + 0.5f), 1.f), p = 2.f * (A - m) / n;
        if (fabsf(a) > A - m) return 0.f;
        const float q = (a + A - m) / p, fa = (q - floorf(q) - 0.5f) * p, w = 0.36f * p;
        const float db = fmaxf(fabsf(b) - (B - 0.012f - w), 0.f);
        return -0.006f * sqrtf(fmaxf(1.f - (fa * fa + db * db) / (w * w), 0.f));
    }
    if (kind == 2 || kind == 3) {
        const float ra = kind == 2 ? 0.84f * fminf(A, B) : 0.24f * A, rb = kind == 2 ? ra : 0.80f * B;
        const float ax = a / ra, bx = b / rb, rr = sqrtf(ax * ax + bx * bx), th = atan2f(bx, ax);
        const float pet = 0.35f + 0.65f * fabsf(cosf((kind == 2 ? 6.f : 8.f) * th));
        float h = 0.006f * sqrtf(fmaxf(1.f - rr * rr / 0.04f, 0.f))
                + (rr < 0.88f ? 0.007f * pet * sinf(3.14159f * fminf(fmaxf((rr - 0.2f) / 0.68f, 0.f), 1.f)) : 0.f)
                + 0.004f * sqrtf(fmaxf(1.f - (rr - 0.96f) * (rr - 0.96f) / 0.0025f, 0.f));
        if (kind == 3) {
            const float sa = fabsf(a), x0 = 0.33f * A, x1 = 0.90f * A;
            if (sa > x0 - 0.02f && sa < x1 + 0.02f) {
                const float u = fminf(fmaxf((sa - x0) / (x1 - x0), 0.f), 1.f), sag = 4.f * u * (1.f - u);
                const float yc = 0.52f * B - 0.95f * B * sag, sl = 0.95f * B * 4.f * (1.f - 2.f * u) / (x1 - x0);
                const float d = fabsf(b - yc) * rsqrtf(1.f + sl * sl), w = 0.0085f * (0.55f + 0.45f * sag);
                h += 0.006f * sqrtf(fmaxf(1.f - d * d / (w * w), 0.f)) * (0.62f + 0.38f * cosf(6.2831853f * (sa - x0) / 0.017f))
                     * (sa >= x0 && sa <= x1 ? 1.f : 0.f);
                const float k0 = ((sa - x0) * (sa - x0) + (b - 0.52f * B) * (b - 0.52f * B)) / 1.44e-4f;
                const float k1 = ((sa - x1) * (sa - x1) + (b - 0.52f * B) * (b - 0.52f * B)) / 1.44e-4f;
                h += 0.005f * (sqrtf(fmaxf(1.f - k0, 0.f)) + sqrtf(fmaxf(1.f - k1, 0.f)));
            }
            h += 0.0035f * smooth(0.010f, 0.007f, fminf(A - fabsf(a), B - fabsf(b)));
        }
        return h;
    }
    if (kind == 4) {
        const float q = a / 0.026f, fa = fabsf(q - floorf(q) - 0.5f) * 0.026f;
        return 0.012f * smooth(0.0095f, 0.0080f, fa);
    }
    if (kind == 5 || kind == 6) {
        const float R = fminf(A, B), rr = sqrtf(a * a + b * b) / R, th = atan2f(b, kind == 5 ? a : -a);
        const float ph = th * (1.f / 6.2831853f) - 0.88f * log2f(fmaxf(rr, 0.04f)), sp = ph - floorf(ph);
        return 0.0035f * smooth(0.f, 0.14f, sp) * smooth(0.64f, 0.5f, sp) * smooth(0.13f, 0.22f, rr) * smooth(1.f, 0.93f, rr)
             + 0.004f * sqrtf(fmaxf(1.f - rr * rr / 0.0256f, 0.f));
    }
    if (kind == 7) {
        const float p = 0.0225f, q = a / p, fa = (q - floorf(q) - 0.5f) * p;
        const float ea = fa / 0.0078f, eb = (b + 0.1f * B) / (0.85f * B);
        return 0.006f * sqrtf(fmaxf(1.f - ea * ea - eb * eb, 0.f)) + 0.003f * smooth(0.0035f, 0.001f, 0.5f * p - fabsf(fa)) * (1.f - t);
    }
    if (kind == 10) {
        const float de = fminf(A - fabsf(a), B - fabsf(b)), m = 0.024f, k = (de - m + 0.005f) / 0.004f;
        return -0.006f * smooth(m, m + 0.006f, de) + 0.003f * sqrtf(fmaxf(1.f - k * k, 0.f));
    }
    if (kind == 11) return 0.5f * fminf(0.012f, 1.2f * B) * (1.f - cosf(3.14159f * t));
    if (kind == 12) return fminf(0.010f, B) * sinf(1.5708f * t);
    if (kind == 13) return 0.005f * smooth(0.40f, 0.44f, t) + 0.004f * (1.f - cosf(3.14159f * fminf(fmaxf((t - 0.78f) / 0.22f, 0.f), 1.f)));
    if (kind == 14) return 0.005f * (1.f - cosf(3.14159f * fminf(fmaxf((t - 0.58f) / 0.42f, 0.f), 1.f)));
    if (kind == 15) {                                            // a cast hood: gadroons over a beaded lip
        const float p = 0.030f, q = a / p, fa = (q - floorf(q) - 0.5f) * p, kl = (b + B - 0.009f) / 0.009f;
        return 0.0065f * sqrtf(fmaxf(1.f - fa * fa / (0.0138f * 0.0138f), 0.f)) * smooth(0.024f, 0.040f, b + B)
             + 0.006f * sqrtf(fmaxf(1.f - kl * kl, 0.f));
    }
    if (kind == 16) {                                            // a cast fireback: a moulded rim, a diaper of lozenges
        const float de = fminf(A - fabsf(a), B - fabsf(b));      // with a boss in each, a great patera in the middle
        float h = 0.007f * smooth(0.f, 0.012f, de) * smooth(0.050f, 0.034f, de) + 0.004f * smooth(0.012f, 0.f, fabsf(de - 0.062f));
        if (de > 0.075f) {
            const float R = 0.42f * fminf(A, B), rr = sqrtf(a * a + b * b) / R;
            if (rr < 1.08f) {
                const float pet = 0.30f + 0.70f * fabsf(cosf(6.f * atan2f(b, a)));
                h += 0.008f * sqrtf(fmaxf(1.f - rr * rr / 0.045f, 0.f))
                   + (rr < 0.92f ? 0.009f * pet * sinf(3.14159f * fminf(fmaxf((rr - 0.2f) / 0.72f, 0.f), 1.f)) : 0.f)
                   + 0.005f * sqrtf(fmaxf(1.f - (rr - 1.f) * (rr - 1.f) / 0.004f, 0.f));
            } else {
                const float p = 0.118f, qa = a / p + 0.37f, qb = b / p + 0.21f, ia = floorf(qa), ib = floorf(qb);
                const float hv = hash1((int)ia + 40, (int)ib + 40, 9161u);
                if (hv < 0.62f) {                                    // (a stamp: a boss in a ring of pearls; not every place has one)
                    const float cx = qa - ia - 0.5f - 0.24f * (hash1((int)ia + 40, (int)ib + 40, 9162u) - 0.5f);
                    const float cy = qb - ib - 0.5f - 0.24f * (hash1((int)ia + 40, (int)ib + 40, 9163u) - 0.5f);
                    const float sz = 0.75f + 0.5f * hash1((int)ia + 40, (int)ib + 40, 9164u), r = sqrtf(cx * cx + cy * cy) / sz;
                    const float th = atan2f(cy, cx) + 6.f * hv;
                    h += 0.0045f * sqrtf(fmaxf(1.f - r * r / 0.012f, 0.f))
                       + 0.0022f * smooth(0.035f, 0.012f, fabsf(r - 0.21f)) * (0.55f + 0.45f * cosf(10.f * th));
                }
            }
        }
        return h;
    }
    return 0.f;
}
// A piece's carving, at P on it: the way the face is turned there (n, from the plain face's), and how much the
// cut shades itself (a flute's bottom, the gaps between dentils).
__device__ void fp_carve(const float* __restrict__ B, const int shape, const int carve, const float3 P, float3* n, float* occ)
{
    const float3 r = f3(P.x - B[0], P.y - B[1], P.z - B[2]), nn = *n;
    if (shape == 5 || shape == 2) {
        if (fabsf(nn.y) > 0.5f && shape == 2) return;            // (a turned piece's flat end)
        const float th = atan2f(r.x, r.z);                       // round it, from the front (its seam is at the back)
        const float3 tg = f3(cosf(th), 0.f, -sinf(th));
        if (shape == 5) {                                        // a shaft: twenty-four flutes, a fillet between each two
            const float q = th * (24.f / 6.2831853f), fq = (q - floorf(q) - 0.5f) * 2.f;
            const float end = smooth(0.010f, 0.035f, B[4] - fabsf(r.y));
            const float qq = fminf(fmaxf(fq / 0.78f, -1.f), 1.f), sn = fabsf(fq) < 0.78f ? 0.92f * qq * end : 0.f;
            *n = norm3(add3(mul3(nn, sqrtf(1.f - sn * sn)), mul3(tg, -sn)));
            *occ = 1.f - 0.3f * (1.f - qq * qq) * end * (fabsf(fq) < 0.78f ? 1.f : 0.f);
            return;
        }
        const float tt = 0.96f * fminf(fmaxf(r.y / B[4], -1.f), 1.f), cs = sqrtf(1.f - tt * tt);
        if (carve == 8) { *n = norm3(f3(nn.x * cs, tt, nn.z * cs)); return; }                       // a torus
        if (carve == 9) { *n = norm3(f3(nn.x * cs, -tt, nn.z * cs)); *occ = 1.f - 0.3f * cs; return; }  // a scotia
        const float R = B[5], a = th * R, e = 0.0012f;           // an echinus: an ovolo of eggs and darts
        const float h0 = fp_relief(carve, a, r.y, 3.2f * R, B[4]);
        const float da = (fp_relief(carve, a + e, r.y, 3.2f * R, B[4]) - h0) / e, db = (fp_relief(carve, a, r.y + e, 3.2f * R, B[4]) - h0) / e;
        *n = norm3(f3(nn.x - tg.x * da, -0.55f - db, nn.z - tg.z * da));
        return;
    }
    float a, b, A, Bv;
    float3 ta, tb = f3(0.f, 1.f, 0.f);
    if (shape == 3) {                                            // a volute: its scroll is on its ends
        if (fabsf(nn.z) < 0.5f) return;
        a = r.x; b = r.y; A = B[3]; Bv = B[3]; ta = f3(1.f, 0.f, 0.f);
    } else if (shape != 0) return;
    else if (fabsf(nn.y) > 0.5f) {                               // under or on a block: only dentils show there
        if (carve != 4) return;
        a = r.x; b = r.z; A = B[3]; Bv = B[5]; ta = f3(1.f, 0.f, 0.f); tb = f3(0.f, 0.f, 1.f);
    } else if (fabsf(nn.z) > 0.5f) { a = r.x; b = r.y; A = B[3]; Bv = B[4]; ta = f3(1.f, 0.f, 0.f); }
    else {
        if (carve == 3) return;
        a = r.z; b = r.y; A = B[5]; Bv = B[4]; ta = f3(0.f, 0.f, 1.f);
    }
    const float e = 0.0012f, h0 = fp_relief(carve, a, b, A, Bv);
    const float da = (fp_relief(carve, a + e, b, A, Bv) - h0) / e, db = (fp_relief(carve, a, b + e, A, Bv) - h0) / e;
    *n = norm3(sub3(nn, add3(mul3(ta, da), mul3(tb, db))));
    *occ = carve == 4 ? 0.5f + 0.5f * h0 / 0.012f : 1.f + 40.f * fminf(h0, 0.f);
}
// What a built surface is made of.  Every one is a relief: a height (metres) at each place on it, from which the
// way the face turns there is taken (its slopes) and how far its hollows are shut in; then its colour unlit and
// its polish: `gloss` = how much of what falls square on it it gives back as a mirror would (0 = none), and FpX
// {how rough (0 a mirror, 1 matt), whether the shine takes the surface's colour (a metal), how open the place is
// to the light of the room (1; a joint's bottom, a pit: less)}.  (a, b) = where on it, metres (along and up; on a
// floor, across and back); ta, tb the ways those run; var = which piece (0..1).  The kinds are MATS on the host side.
// (raw: a broken face, its skin gone; mm: mortar.  A joint the place is in, for the lights to shade it by: jD how
// far below the faces (m; 0 = none), j1 how far to the top of the arris on the side (jx jy jz) points to, j2 to
// the one over the way; (nx ny nz) the wall's own normal)
struct FpX { float rough, metal, cav; float raw = 0.f, mm = 0.f, jD = 0.f, j1 = 0.f, j2 = 0.f;
             float jx = 0.f, jy = 0.f, jz = 0.f, nx = 0.f, ny = 0.f, nz = 1.f;
             float px = 0.f, py = 0.f, pz = 0.f, jf = 1.f, rz = -1.f, ra = 0.f; int rm = 0; float3 rt, rn; };   // (rz: how deep in a ribbed face the place is, ra where along it, of which: RIBS)
                 // (where the spot is; what its own relief lets in of the fire's light)
// vnoise, and its slopes with it (d/dx, d/dy): a rough face's turn comes with its height, in one go
__device__ float vnoise_g(const float x, const float y, const unsigned seed, float* gx, float* gy) {
    const float fx = floorf(x), fy = floorf(y);
    const int ix = (int)fx, iy = (int)fy;
    const float ux = x - fx, uy = y - fy, tx = ux * ux * (3.f - 2.f * ux), ty = uy * uy * (3.f - 2.f * uy);
    const float a = hash1(ix, iy, seed), b = hash1(ix + 1, iy, seed);
    const float c = hash1(ix, iy + 1, seed), d = hash1(ix + 1, iy + 1, seed);
    *gx = 6.f * ux * (1.f - ux) * ((1.f - ty) * (b - a) + ty * (d - c));
    *gy = 6.f * uy * (1.f - uy) * ((1.f - tx) * (c - a) + tx * (d - b));
    return (1.f - ty) * ((1.f - tx) * a + tx * b) + ty * ((1.f - tx) * c + tx * d);
}
// (a grain of height `amp` m at `f` a metre, added to the slopes sa, sb = -dh/da, -dh/db)
__device__ __forceinline__ void fp_grain(const float a, const float b, const float f, const float amp, const unsigned seed,
                                         float* sa, float* sb) {
    float gx, gy; vnoise_g(a * f, b * f, seed, &gx, &gy);
    *sa -= amp * f * gx; *sb -= amp * f * gy;
}
// masonry: blocks bw x bh laid breaking joint (lap; irr: each course's own shift besides), joints jw wide and jd
// deep, arrises rounded over rnd, each block out of true by lift, its face rough by ra at rf a metre; spall: how
// many of them (0..1) have lost part of their face.  Its height (m), and with it sa, sb = -dh/da, -dh/db: the
// arris's turn is the joint's own profile, a block's lean its own, the grain a noise's slopes (one evaluation;
// it was three heights and their differences).  sp = how far into a spalled scar (0..1).
struct Mas { float bw, bh, lap, irr, jw, jd, rnd, lift, ra, rf, spall; };
__device__ float fp_mason(const float a, const float b, const Mas m, const unsigned seed,
                          float* id, float* jm, float* fa, float* fb, float* sa, float* sb, float* sp)
{
    const float row = floorf(b / m.bh);
    const float av = a / m.bw + (((int)row) & 1) * m.lap + m.irr * (hash1((int)row, 77, seed) - 0.5f), ia = floorf(av);
    *fa = av - ia - 0.5f; *fb = b / m.bh - row - 0.5f;
    *id = hash1((int)ia, (int)row, seed);
    const float ea = (0.5f - fabsf(*fa)) * m.bw, eb = (0.5f - fabsf(*fb)) * m.bh;
    const bool perp = ea < eb;                                   // the nearer joint is a perpend (else a bed joint)
    // the arris wanders, and here and there is knocked off
    const float wob = vnoise(a * 8.3f, b * 8.3f, seed + 1u) + 0.6f * vnoise(a * 31.f + 0.7f * b, b * 31.f, seed + 9u) - 0.8f;
    const float chip = smooth(0.70f, 0.95f, vnoise(a * 27.f + 31.f * *id, b * 27.f, seed + 2u));
    const float ee = (perp ? ea : eb) + 0.3f * m.jw * wob - fminf(2.5f * m.rnd, 0.0042f) * chip;
    const float q = fminf(fmaxf((ee - 0.5f * m.jw) / m.rnd, 0.f), 1.f), t = q * q * (3.f - 2.f * q);
    const unsigned ib = (unsigned)(*id * 65535.f);
    const float tx = 1.4f * (hash1(ib, seed + 5u) - 0.5f), ty = 1.4f * (hash1(ib, seed + 8u) - 0.5f);
    float face = m.lift * ((hash1(ib, seed + 4u) - 0.5f) + tx * *fa + ty * *fb);
    float ga = -t * m.lift * tx / m.bw, gb = -t * m.lift * ty / m.bh;
    *sp = 0.f;
    if (t > 0.f) {                                               // the face: its grain, in two sizes
        float g1x, g1y, g2x, g2y;
        vnoise_g(a * m.rf, b * m.rf, seed + 3u, &g1x, &g1y);
        vnoise_g((0.8f * a + 0.6f * b) * 2.6f * m.rf, (0.8f * b - 0.6f * a) * 2.6f * m.rf, seed + 6u, &g2x, &g2y);    // (turned: no lattice shows)
        const float k = t * m.ra * m.rf;
        ga += k * (g1x + 1.1f * (0.8f * g2x - 0.6f * g2y)); gb += k * (g1y + 1.1f * (0.6f * g2x + 0.8f * g2y));
        if (m.spall > 0.f && hash1(ib, seed + 12u) < m.spall) {     // the odd one has spalled: a shallow ragged scar
            const float f = 23.f;
            float sx, sy;
            const float s0 = vnoise_g(a * f + 37.f * *id, b * f, seed + 13u, &sx, &sy);
            const float qs = fminf(fmaxf((s0 - 0.40f) / 0.09f, 0.f), 1.f), g = qs * qs * (3.f - 2.f * qs);
            const float dg = 0.0034f * 6.f * qs * (1.f - qs) / 0.09f * f * t;
            face -= 0.0034f * g; *sp = g * t;
            ga += dg * sx; gb += dg * sy;
        }
    }
    const float mort = -m.jd;
    if (t < 1.f) {                                               // the joint: sandy mortar, raked back; the arris up out of it
        float gx, gy;
        vnoise_g(a * 97.f + b * 61.f, b * 97.f - a * 61.f, seed + 7u, &gx, &gy);
        const float k = (1.f - t) * m.jd * 34.f;
        ga += k * gx; gb += k * gy;
        const float rise = (face - mort) * 6.f * q * (1.f - q) / m.rnd;
        if (perp) ga += rise * (*fa > 0.f ? 1.f : -1.f); else gb += rise * (*fb > 0.f ? 1.f : -1.f);
    }
    *jm = 1.f - t; *sa = ga; *sb = gb;
    return mort + (face - mort) * t;
}
// a pressed majolica tile's relief (px, py from its middle, in tiles; 0..1): a raised line round it, a flower of
// eight petals on a boss in a ring, a leaf in each corner
__device__ __forceinline__ float fp_tile_h2(const float px, const float py) {
    const float rr = sqrtf(px * px + py * py), th = atan2f(py, px);
    const float pet = 0.5f + 0.5f * cosf(8.f * th);
    float h = smooth(0.085f, 0.055f, rr)                                            // the boss
            + 0.75f * smooth(0.030f, 0.012f, fabsf(rr - 0.20f - 0.085f * pet))      // the petals' raised outline
            + 0.35f * smooth(0.115f + 0.085f * pet, 0.08f, rr) * smooth(0.05f, 0.11f, rr)   // ... and their swell
            + 0.8f * smooth(0.020f, 0.008f, fabsf(rr - 0.37f));                      // the ring
    const float cx = 0.5f - fabsf(px), cy = 0.5f - fabsf(py);                        // from the nearer edges
    h += 0.7f * smooth(0.016f, 0.006f, fabsf(fminf(cx, cy) - 0.045f));              // the line round it
    const float lx = cx - 0.045f, ly = cy - 0.045f, ld = (lx + ly) * 0.70711f, lw = (lx - ly) * 0.70711f;
    if (lx > 0.f && ly > 0.f) {                                                      // the corner leaf, its midrib
        const float leaf = smooth(0.f, 0.02f, 0.052f * sinf(3.14159f * fminf(ld / 0.19f, 1.f)) - fabsf(lw));
        h += leaf * (0.55f - 0.35f * smooth(0.012f, 0.f, fabsf(lw)));
    }
    return h;
}
// a damask paper's figure (0 ground, 1 figure): an ogee trellis, a palmette in each of its eyes, half-dropped
__device__ float fp_damask(const float a, const float b) {
    const float cw = 0.27f, ch = 0.40f;
    const float col = floorf(a / cw), x = a / cw - col - 0.5f, bb = b / ch + 0.5f * (((int)col) & 1);
    const float y = bb - floorf(bb) - 0.5f;
    const float og = fabsf(fabsf(x) - 0.5f * (0.5f + 0.5f * cosf(6.2831853f * y)) * 0.92f);
    float m = smooth(0.050f, 0.030f, og);
    const float rr = sqrtf(x * x * 1.6f + y * y), th = atan2f(x, y);
    const float lobe = 0.30f * powf(fabsf(cosf(2.5f * th)), 0.6f) * (0.65f + 0.35f * cosf(th));
    m = fmaxf(m, smooth(lobe + 0.012f, lobe - 0.012f, rr));
    m = fmaxf(m, smooth(0.055f, 0.040f, sqrtf(x * x + (y + 0.33f) * (y + 0.33f))));
    return m * (1.f - smooth(0.035f, 0.02f, rr));
}
// Brick.  A wall of it is not a pattern: each brick is its own size and is laid a hair out of square, so no joint is
// as wide as the next; its arris is worn round, bitten here and there, a corner knocked off; its face is its own
// (pressed smooth, sanded, creased as the clot was thrown, weathered rough), pitted where a stone burst out in the
// kiln, flecked with iron and lime.  The mortar lies back from the faces: sandy, uneven, dropped out in places.
// vary: how much a brick's sides differ (0..1 of half a joint); pits: how many; worn: how knocked about.
// Its height (m) and its slopes sa, sb = -dh/da, -dh/db, in one evaluation; Brk: what fp_matl colours it by (mm
// mortar, edge 0 in the joint .. 1 on the face, raw a broken face, pit, spk a fleck (dark < 0 < pale), g1 g2 blot
// its grain and patches) and the joint for the lights (D below the faces, d1 to the top of this brick's arris,
// d2 to the one's over the way, (ax, ay) towards this brick, in a and b).
struct BrkP { float bw, bh, lap, irr, jw, jd, rnd, lift, ra, spall, vary, pits, worn; };
struct Brk { float mm, edge, raw, pit, spk, g1, g2, blot, D, d1, d2, ax, ay; };
__device__ float fp_brick(const float a, const float b, const BrkP m, const unsigned seed,
                          float* id, float* fa, float* fb, float* sa, float* sb, Brk* k, const float px = 0.f)
{
    // (px: a pixel's size on the face, m.  The finest of it is there only where the pixels can hold it, and fades
    // out as it nears two of them; 0: not known, and the face is as it was before there was a fine scale)
    const int row = (int)floorf(b / m.bh);
    const float av = a / m.bw + (row & 1) * m.lap + m.irr * (hash1(row, 77, seed) - 0.5f), ia = floorf(av);
    *fa = av - ia - 0.5f; *fb = b / m.bh - row - 0.5f;
    *id = hash1((int)ia, row, seed);
    const unsigned ib = (unsigned)(*id * 65535.f);
    const float sga = *fa > 0.f ? 1.f : -1.f, sgb = *fb > 0.f ? 1.f : -1.f;
    const float wear = m.worn * (0.5f + hash1(ib, seed + 25u));
    const float rnd = m.rnd * (0.6f + 0.9f * hash1(ib, seed + 26u));
    // to the cell's edges (the joints' middles); this brick's own sides stand back from them, each by its own
    // amount, and more at one end than the other (th: how far out of square it lies)
    const float xa = (0.5f - fabsf(*fa)) * m.bw, xb = (0.5f - fabsf(*fb)) * m.bh;
    const float th = 0.03f * m.vary * (hash1(ib, seed + 24u) - 0.5f);
    const float ja = 0.5f * m.jw * (1.f + m.vary * (2.f * hash1(ib, seed + (sga > 0.f ? 20u : 21u)) - 1.f)) + th * sga * *fb * m.bh;
    const float jb = 0.5f * m.jw * (1.f + m.vary * (2.f * hash1(ib, seed + (sgb > 0.f ? 22u : 23u)) - 1.f)) - th * sgb * *fa * m.bw;
    const float wob = (vnoise(a * 23.f, b * 23.f, seed + 1u) - 0.5f) * 0.0020f * wear;     // (the arris wanders)
    const float da = xa - ja + wob, db = xb - jb + wob;
    // a corner knocked off: most a little, the odd one a thumb's width
    const float hc = hash1(ib, seed + 30u + (sga > 0.f ? 1u : 0u) + (sgb > 0.f ? 2u : 0u));
    const float cn = wear * (0.0012f + 0.011f * hc * hc * hc), dc = (da + db - cn) * 0.70711f;
    const bool perp = da < db;                                   // the nearer joint is a perpend (else a bed joint)
    const float de = fminf(da, db);
    float d0 = de, gda = perp ? -sga : 0.f, gdb = perp ? 0.f : -sgb;      // into the brick from its arris, and which way that is
    float knock = 0.f;
    if (dc < de) { d0 = dc; gda = -0.70711f * sga; gdb = -0.70711f * sgb; knock = smooth(0.0035f, 0.007f, cn); }
    // ... and bites out of it, long and shallow along the arris
    const float cb = smooth(0.62f, 0.92f, vnoise(a * (perp ? 90.f : 26.f) + 37.f * *id, b * (perp ? 26.f : 90.f), seed + 2u));
    const float d = d0 - cb * wear * 0.0045f;
    const float q = fminf(fmaxf(d / rnd, 0.f), 1.f), t = q * q * (3.f - 2.f * q);
    k->mm = smooth(0.0005f, -0.0005f, de);
    const float tx = 1.4f * (hash1(ib, seed + 5u) - 0.5f), ty = 1.4f * (hash1(ib, seed + 8u) - 0.5f);
    float face = m.lift * ((hash1(ib, seed + 4u) - 0.5f) + tx * *fa + ty * *fb);            // (each a hair out of true)
    float ga = -t * m.lift * tx / m.bw, gb = -t * m.lift * ty / m.bh;
    float spall = 0.f;
    k->pit = 0.f; k->spk = 0.f; k->g1 = 0.5f; k->g2 = 0.5f; k->blot = 0.5f;
    if (t > 0.f) {                                               // the face
        const float kind = hash1(ib, seed + 27u);                // pressed smooth | sanded | creased | weathered rough
        const float rg = t * m.ra * (kind < 0.22f ? 0.45f : kind > 0.80f ? 1.8f : 1.f);
        const float f1 = 85.f, f2 = 230.f;
        float g1x, g1y, g2x, g2y;
        k->g1 = vnoise_g(a * f1 + 11.f * *id, b * f1, seed + 3u, &g1x, &g1y);
        k->g2 = vnoise_g((0.8f * a + 0.6f * b) * f2, (0.8f * b - 0.6f * a) * f2, seed + 6u, &g2x, &g2y);    // (turned: no lattice shows)
        const float w2 = px > 0.f ? smooth(2.2f * px, 3.6f * px, 1.f / f2) : 1.f;
        k->g2 = 0.5f + w2 * (k->g2 - 0.5f);
        ga -= rg * (0.8f * f1 * g1x + w2 * 0.6f * f2 * (0.8f * g2x - 0.6f * g2y));
        gb -= rg * (0.8f * f1 * g1y + w2 * 0.6f * f2 * (0.6f * g2x + 0.8f * g2y));
        if (kind > 0.45f && kind <= 0.80f) {                     // creases: the folds of the clot, lying along it, wavering
            float cx, cy;
            const float ph = a * 24.f + 40.f * *id;
            vnoise_g(a * 13.f + 9.f * *id, b * 115.f + 2.2f * sinf(ph), seed + 9u, &cx, &cy);
            ga -= 0.0016f * t * (13.f * cx + 52.8f * cosf(ph) * cy);
            gb -= 0.0016f * t * 115.f * cy;
        }
        float v1, v2, vid, vox, voy;                             // pits and flecks: a cell each
        const float fv = 95.f, pr = (kind > 0.80f ? 2.2f : 1.f) * m.pits;
        voro(a * fv + 13.f * *id, b * fv, seed + 10u, &v1, &v2, &vid, &vox, &voy);
        if (vid < pr) {
            const float u = vid / pr, r0 = 0.06f + 0.30f * u * u * u, r1 = 0.4f * r0;
            const float tq = fminf(fmaxf((v1 - r0) / (r1 - r0), 0.f), 1.f), pd = 0.0016f * (0.5f + 2.5f * r0);
            k->pit = tq * tq * (3.f - 2.f * tq);
            face -= pd * k->pit;
            const float dv = t * pd * 6.f * tq * (1.f - tq) / (r0 - r1) * fv / fmaxf(v1, 1e-4f);
            ga += dv * vox; gb += dv * voy;
        } else if (vid > 0.975f) k->spk = smooth(0.15f, 0.07f, v1);        // (lime, grog: pale)
        else if (vid > 0.93f) k->spk = -smooth(0.17f, 0.08f, v1);          // (iron: dark)
        k->blot = vnoise(a * 17.f + 50.f * *id, b * 17.f, seed + 7u);
        if (px > 0.f) {                                          // ---- the fine scale: fired clay close to
            // its grit: the sand it was moulded in, the clay's own grain (1.7 mm)
            const float w3 = smooth(2.2f * px, 3.6f * px, 0.00167f);
            if (w3 > 0.f) {
                float g3x, g3y;
                const float g3 = vnoise_g((0.6f * a - 0.8f * b) * 600.f + 7.f * *id, (0.8f * a + 0.6f * b) * 600.f, seed + 40u, &g3x, &g3y);
                const float r3 = w3 * rg * 0.42f * 600.f * (kind < 0.22f ? 0.6f : 1.f);
                ga -= r3 * (0.6f * g3x + 0.8f * g3y); gb -= r3 * (0.6f * g3y - 0.8f * g3x);
                k->g2 += w3 * 1.0f * (g3 - 0.5f);
            }
            // pin-holes where a pebble or a straw burnt out, and grains: quartz pale, iron and cinder dark (about 1 mm)
            const float w4 = smooth(1.6f * px, 2.8f * px, 0.0012f);
            if (w4 > 0.f) {
                float u1, u2, uid, uox, uoy;
                const float fu = 300.f, dens = fminf(m.pits * 25.f, 1.f);                 // (a close-grained brick has fewer)
                const float thr = (kind > 0.80f ? 0.22f : kind < 0.22f ? 0.05f : 0.11f) * dens * dens;
                voro(a * fu + 5.f * *id, b * fu, seed + 41u, &u1, &u2, &uid, &uox, &uoy);
                if (uid < thr) {
                    const float u = uid / thr, r0 = 0.12f + 0.15f * u, r1 = 0.4f * r0;
                    const float tq = fminf(fmaxf((u1 - r0) / (r1 - r0), 0.f), 1.f), ps = tq * tq * (3.f - 2.f * tq), pd = 0.0005f;
                    k->pit = fmaxf(k->pit, 0.8f * w4 * ps);
                    face -= w4 * pd * ps;
                    const float dv = w4 * t * pd * 6.f * tq * (1.f - tq) / (r0 - r1) * fu / fmaxf(u1, 1e-4f);
                    ga += dv * uox; gb += dv * uoy;
                } else if (uid > 0.92f - 0.07f * dens && k->spk == 0.f)
                    k->spk = w4 * (uid > 0.92f ? 0.9f : -0.7f) * smooth(0.17f, 0.08f, u1);
            }
            // a hairline crack in the odd one, from a bed joint part or all of the way across: it dried too fast
            const float w5 = smooth(0.00062f, 0.00046f, px);
            if (w5 > 0.f && hash1(ib, seed + 42u) < 0.24f) {
                const float la = *fa * m.bw, lb = *fb * m.bh, sg = hash1(ib, seed + 43u) < 0.5f ? 1.f : -1.f;
                const float c0 = (hash1(ib, seed + 44u) - 0.5f) * 0.64f * m.bw, tl = 0.6f * (hash1(ib, seed + 45u) - 0.5f);
                const float wn = vnoise(lb * 150.f + 31.f * *id, 3.7f * *id, seed + 46u) + 0.4f * vnoise(lb * 520.f, 9.1f * *id, seed + 47u);
                const float dcr = la - c0 - tl * lb - 0.0042f * (wn - 0.7f);
                const float len = 0.35f + 0.9f * hash1(ib, seed + 48u), live = smooth(len, len - 0.25f, sg * *fb + 0.5f);
                const float hw = fmaxf(0.00022f, 0.75f * px), cq = w5 * live * fmaxf(1.f - fabsf(dcr) / hw, 0.f);
                if (cq > 0.f) {
                    const float cd = fminf(0.0004f, 1.1f * hw);
                    k->pit = fmaxf(k->pit, 0.9f * cq);
                    face -= cd * cq;
                    ga -= t * w5 * live * cd / hw * (dcr > 0.f ? 1.f : -1.f);
                }
            }
        }
        if (m.spall > 0.f && hash1(ib, seed + 12u) < m.spall) {  // the odd one has lost part of its face: a ragged scar
            const float f = 21.f;
            float sx, sy;
            const float s0 = vnoise_g(a * f + 37.f * *id, b * f, seed + 13u, &sx, &sy) + 0.12f * (k->g1 - 0.5f);
            const float qs = fminf(fmaxf((s0 - 0.60f) / 0.05f, 0.f), 1.f);
            spall = qs * qs * (3.f - 2.f * qs);
            face -= 0.0040f * spall;
            const float dg = t * 0.0040f * 6.f * qs * (1.f - qs) / 0.05f * f;
            ga += dg * sx; gb += dg * sy;
        }
    }
    float mort = -m.jd;
    if (t < 1.f) {                                               // the joint: sandy mortar, back from the faces, uneven
        const float ml = vnoise(a * 14.f, b * 14.f, seed + 14u);
        mort = -m.jd * (0.65f + 0.7f * ml + 1.3f * smooth(0.22f, 0.10f, ml));               // (dropped out here and there)
        float gx, gy;
        const float wm = px > 0.f ? smooth(2.2f * px, 3.6f * px, 0.00167f) : 1.f;      // (its grit: 1.7 mm)
        float grit = 0.5f;
        if (wm > 0.f) {
            grit = 0.5f + wm * (vnoise_g(a * 520.f + b * 300.f, b * 520.f - a * 300.f, seed + 15u, &gx, &gy) - 0.5f);
            ga -= wm * (1.f - t) * 0.00030f * (520.f * gx - 300.f * gy); gb -= wm * (1.f - t) * 0.00030f * (300.f * gx + 520.f * gy);
        }
        const float w6 = px > 0.f ? smooth(1.4f * px, 2.4f * px, 0.0009f) : 0.f;
        if (w6 > 0.f) {                                          // its sand: grain by grain, each its own tone, standing proud
            float u1, u2, uid, uox, uoy;
            const float fu = 450.f;
            voro(a * fu + 3.f, b * fu, seed + 49u, &u1, &u2, &uid, &uox, &uoy);
            const float r0 = 0.20f + 0.22f * hash1((unsigned)(uid * 65535.f), seed + 50u), r1 = 0.5f * r0;
            const float tq = fminf(fmaxf((u1 - r0) / (r1 - r0), 0.f), 1.f), gs = tq * tq * (3.f - 2.f * tq);
            grit += w6 * gs * (1.7f * uid - 0.75f);
            const float dv = w6 * (1.f - t) * 0.00016f * 6.f * tq * (1.f - tq) / (r0 - r1) * fu / fmaxf(u1, 1e-4f);
            ga -= dv * uox; gb -= dv * uoy;
        }
        if (t <= 0.f) { k->g2 = grit; k->blot = ml; }
        const float rise = (face - mort) * 6.f * q * (1.f - q) / rnd;                       // (the arris, up out of it)
        ga -= rise * gda; gb -= rise * gdb;
    }
    const float h = mort + (face - mort) * t;
    k->edge = t;
    k->raw = fminf((1.f - k->mm) * (1.f - t) * fminf(cb + knock, 1.f) + spall * t, 1.f);
    k->D = 0.f; k->d1 = 0.f; k->d2 = 0.f; k->ax = gda; k->ay = gdb;
    if (t < 1.f) {                                               // (the brick over the way: its own side, its own arris)
        int nia, nrow; unsigned sd;
        if (perp) { nrow = row; nia = (int)ia + (sga > 0.f ? 1 : -1); sd = sga > 0.f ? 21u : 20u; }
        else {
            nrow = row + (sgb > 0.f ? 1 : -1); sd = sgb > 0.f ? 23u : 22u;
            nia = (int)floorf(a / m.bw + (nrow & 1) * m.lap + m.irr * (hash1(nrow, 77, seed) - 0.5f));
        }
        const unsigned nb = (unsigned)(hash1(nia, nrow, seed) * 65535.f);
        k->D = fmaxf(face - h, 0.f);
        k->d1 = fmaxf(rnd - d, 0.f);
        k->d2 = fmaxf(d + (perp ? ja : jb) + 0.5f * m.jw * (1.f + m.vary * (2.f * hash1(nb, seed + sd) - 1.f))
                      + m.rnd * (0.6f + 0.9f * hash1(nb, seed + 26u)), 0.f);
    }
    *sa = ga; *sb = gb;
    return h;
}
// A built surface's relief: its height (m), and with it its slopes sa, sb = -dh/da, -dh/db (a glazed tile's pressed
// figure and nothing else is left to fp_matl, by differences of fp_tile_h2: it has no noise in it).
__device__ float fp_height(const int mat, const float a, const float b, const float var, const unsigned seed,
                           float* id, float* jm, float* fa, float* fb, float* sa, float* sb, float* sp)
{
    *id = 0.5f; *jm = 0.f; *fa = 0.f; *fb = 0.f; *sa = 0.f; *sb = 0.f; *sp = 0.f;
    if (mat == 1) {                                              // dressed stone in big courses, tooled
        const Mas m = {0.62f, 0.31f, 0.42f, 0.22f, 0.007f, 0.0042f, 0.0062f, 0.0030f, 0.0014f, 42.f, 0.f};
        const float h = fp_mason(a, b, m, seed + 211u, id, jm, fa, fb, sa, sb, sp);
        // (the mason's chisel: each block droved its own way, the strokes a centimetre apart and not quite straight)
        const float th = 1.1f + 0.9f * (*id - 0.5f), cs = cosf(th), sn = sinf(th);
        const float qq = (a * cs + b * sn) / 0.011f + 2.5f * vnoise(a * 9.f, b * 9.f, seed + 215u), fq = qq - floorf(qq) - 0.5f;
        const float x = fminf(fmaxf(4.f * fabsf(fq) - 1.f, 0.f), 1.f);
        const float amp = 0.0008f * (1.f - *jm) * (0.3f + 0.7f * vnoise(a * 4.f, b * 4.f, seed + 216u));
        const float dq = amp * 24.f * x * (1.f - x) * (fq > 0.f ? 1.f : -1.f) / 0.011f;
        *sa += dq * cs; *sb += dq * sn;
        return h - amp * x * x * (3.f - 2.f * x);
    }
    if (mat == 3) {                                              // cast iron: the sand's grain, the casting's own unevenness
        fp_grain(a, b, 330.f, 0.00011f, seed + 331u, sa, sb); fp_grain(a, b, 19.f, 0.0006f, seed + 332u, sa, sb);
        return 0.f;
    }
    if (mat == 4) {                                              // glazed tiles, six inches square, pressed in relief
        const float s = 0.1524f, av = a / s, bv = b / s, ia = floorf(av), ib = floorf(bv);
        *fa = av - ia - 0.5f; *fb = bv - ib - 0.5f; *id = hash1((int)ia, (int)ib, seed + 221u);
        const float ea = (0.5f - fabsf(*fa)) * s, eb = (0.5f - fabsf(*fb)) * s;
        const float q = fminf(fmaxf((fminf(ea, eb) - 0.0010f) / 0.0020f, 0.f), 1.f), t = q * q * (3.f - 2.f * q);
        *jm = 1.f - t;
        const float rise = 0.0020f * 6.f * q * (1.f - q) / 0.0020f;
        if (ea < eb) *sa += rise * (*fa > 0.f ? 1.f : -1.f); else *sb += rise * (*fb > 0.f ? 1.f : -1.f);
        fp_grain(a, b, 48.f, 0.00007f * t, seed + 222u, sa, sb);
        return 0.f;
    }
    if (mat == 5 || mat == 12 || mat == 16) { fp_grain(a, b, 26.f, 0.00005f, seed + 235u, sa, sb); return 0.f; }   // polished stone
    if (mat == 6) {                                              // flagstones: riven, worn hollow, wide joints
        const Mas m = {0.74f, 0.47f, 0.37f, 0.35f, 0.016f, 0.006f, 0.010f, 0.0035f, 0.0009f, 95.f, 0.f};
        const float h = fp_mason(a, b, m, seed + 241u, id, jm, fa, fb, sa, sb, sp);
        const float k = 1.f - *jm, ha = 1.f - 4.f * *fa * *fa, hb = 1.f - 4.f * *fb * *fb;
        *sa -= k * 0.0025f * 8.f * *fa * hb / m.bw; *sb -= k * 0.0025f * 8.f * *fb * ha / m.bh;       // (trodden hollow)
        fp_grain(a + 9.f * *id, b, 11.f, 0.0045f * k, seed + 243u, sa, sb);                          // (riven: in low swells)
        return h - k * 0.0025f * ha * hb;
    }
    if (mat == 7) {                                              // trodden earth: clods, small stones bedded in it
        float f1, f2, vid, ox, oy;
        voro(a * 24.f, b * 24.f, seed + 256u, &f1, &f2, &vid, &ox, &oy);
        const float kw = (0.6f + 0.9f * vnoise(a * 61.f + 40.f * vid, b * 61.f, seed + 259u)) * (1.9f - 1.2f * vid), w = f1 * kw;
        *id = vid; *jm = w;
        fp_grain(a, b, 7.f, 0.030f, seed + 257u, sa, sb); fp_grain(a, b, 37.f, 0.0075f, seed + 258u, sa, sb);
        fp_grain(a, b, 160.f, 0.0019f, seed + 255u, sa, sb);
        if (vid > 0.80f) {
            const float x = fminf(fmaxf((w - 0.04f) / 0.22f, 0.f), 1.f), ds = 0.006f * 6.f * x * (1.f - x) / 0.22f * kw * 24.f / fmaxf(f1, 1e-3f);
            *sa -= ds * ox; *sb -= ds * oy;
        }
        return 0.f;
    }
    if (mat == 8) {                                              // a field stone: lumpy, creased where it broke, grained
        const float av = a + 11.f * var;
        float g1x, g1y, g2x, g2y;
        const float w1 = vnoise_g(av * 5.f, b * 5.f, seed + 264u, &g1x, &g1y);
        const float n2 = vnoise_g(av * 7.f + 1.5f * w1, b * 7.f, seed + 266u, &g2x, &g2y), cr = fabsf(2.f * n2 - 1.f);
        const float x = fminf(cr / 0.45f, 1.f), dc = 0.007f * 6.f * x * (1.f - x) / 0.45f * 2.f * (n2 > 0.5f ? 1.f : -1.f) * 7.f;
        *jm = smooth(0.30f, 0.f, cr); *id = w1;
        *sa = -(0.034f * 5.f * g1x + dc * g2x); *sb = -(0.034f * 5.f * g1y + dc * g2y);
        fp_grain(av, b, 13.f, 0.010f, seed + 263u, sa, sb); fp_grain(av, b, 31.f, 0.0045f, seed + 265u, sa, sb);
        fp_grain(av, b, 120.f, 0.0015f, seed + 268u, sa, sb);
        return 0.f;
    }
    if (mat == 9 || mat == 10) {                                 // polished metal: drawn
        float gx, gy; vnoise_g(a * 25.f, b * 650.f, seed + 341u, &gx, &gy);
        *sb -= 0.000012f * 650.f * gy;
        return 0.f;
    }
    if (mat == 11) { fp_grain(a, b, 5.f, 0.0018f, seed + 271u, sa, sb); fp_grain(a, b, 110.f, 0.00018f, seed + 272u, sa, sb); return 0.f; }
    if (mat == 13) {                                             // quarry tiles, set on the diagonal
        const Mas m = {0.108f, 0.108f, 0.f, 0.f, 0.0040f, 0.0016f, 0.0012f, 0.0006f, 0.00010f, 190.f, 0.f};
        float ra, rb;
        const float h = fp_mason(0.70711f * (a + b), 0.70711f * (b - a), m, seed + 291u, id, jm, fa, fb, &ra, &rb, sp);
        *sa = 0.70711f * (ra - rb); *sb = 0.70711f * (ra + rb);
        return h;
    }
    if (mat == 14) {                                             // wrought iron: the hammer's facets, scale
        float f1, f2, vid, ox, oy;
        voro(a * 30.f + 7.f * var, b * 30.f, seed + 304u, &f1, &f2, &vid, &ox, &oy);
        *id = vid;
        *sa = 0.072f * ox; *sb = 0.072f * oy;
        fp_grain(a, b, 120.f, 0.00035f, seed + 302u, sa, sb);
        return 0.f;
    }
    if (mat == 15) {                                             // painted joinery: the grain under the paint, the brush across it
        float gx, gy; vnoise_g(a * 300.f, b * 9.f, seed + 312u, &gx, &gy); *sa -= 0.00018f * 300.f * gx;
        vnoise_g(a * 30.f, b * 800.f, seed + 313u, &gx, &gy); *sb -= 0.00005f * 800.f * gy;
        return 0.f;
    }
    if (mat == 18) { float gx, gy; vnoise_g(a * 420.f, b * 12.f, seed + 361u, &gx, &gy); *sa -= 0.00012f * 420.f * gx; return 0.f; }   // polished wood: its pores
    if (mat == 17) {                                             // a damask paper
        *jm = fp_damask(a, b);
        fp_grain(a, b, 4.f, 0.0010f, seed + 351u, sa, sb); fp_grain(a, b, 160.f, 0.00007f, seed + 352u, sa, sb);
        return 0.f;
    }
    return 0.f;
}
// SCANS: photographed and measured surfaces (log_fire_scans/: Poly Haven, CC0), each a square that repeats, `size` m of
// it: A colour (as its root) and roughness, B the normal's x and y, the height, every size down to a dot after it.
struct ScanT { const uchar4* A; const uchar4* B; float size, relief, r, g, b, turn; };
__device__ ScanT SCN[16];
__device__ __forceinline__ float4 scan1(const uchar4* p, const int n, const float u, const float v) {
    const float x = u * n - 0.5f, y = v * n - 0.5f, fx = floorf(x), fy = floorf(y), tx = x - fx, ty = y - fy;
    const int m = n - 1, x0 = (int)fx & m, y0 = (int)fy & m, x1 = (x0 + 1) & m, y1 = (y0 + 1) & m;
    const uchar4 a = p[y0 * n + x0], b = p[y0 * n + x1], c = p[y1 * n + x0], d = p[y1 * n + x1];
    const float wa = (1.f - tx) * (1.f - ty), wb = tx * (1.f - ty), wc = (1.f - tx) * ty, wd = tx * ty;
    return make_float4(wa * a.x + wb * b.x + wc * c.x + wd * d.x, wa * a.y + wb * b.y + wc * c.y + wd * d.y,
                       wa * a.z + wb * b.z + wc * c.z + wd * d.z, wa * a.w + wb * b.w + wc * c.w + wd * d.w);
}
// (u to the right, v up; lod: how many halvings down)
__device__ float4 scan(const uchar4* p, const float u, const float v, const float lod) {
    const float l = fminf(fmaxf(lod, 0.f), 10.f); const int l0 = (int)l; const float t = l - l0;
    int n = 2048; const uchar4* q = p;
    for (int i = 0; i < l0; ++i) { q += n * n; n >>= 1; }
    const float4 a = scan1(q, n, u, -v);
    if (t < 0.02f) return a;
    const float4 b = scan1(q + n * n, n >> 1, u, -v);
    return make_float4(a.x + t * (b.x - a.x), a.y + t * (b.y - a.y), a.z + t * (b.z - a.z), a.w + t * (b.w - a.w));
}
__device__ __forceinline__ int scan_of(const int mat) {
    switch (mat) { case 26: return 0; case 27: return 1; case 0: case 19: return 2; case 2: return 3; case 1: return 4; case 6: return 5;
                   case 11: return 6; case 7: return 7; case 8: return 8; case 29: return 9; case 30: return 10; default: return -1; }
}
// RIBS: a wall that is not flat.  29 stone cut in flutes, 52 mm apart and 12 deep, a narrow flat between; 30 slats of
// walnut 29 mm wide, their edges eased, 15 mm apart, 17 proud of black felt.  How deep the face lies at a, and its slope.
#define RIB_D 0.017f
__device__ __forceinline__ float rib(const int mat, const float a, float* dd) {
    if (mat == 29) {
        const float p = 0.052f, hw = 0.0235f, D = 0.012f, t = (a - p * floorf(a / p) - 0.5f * p) / hw;
        if (fabsf(t) >= 1.f) { *dd = 0.f; return 0.f; }
        const float q = sqrtf(1.f - t * t);
        *dd = -D * t / (hw * fmaxf(q, 0.18f));
        return D * q;
    }
    const float p = 0.044f, hw = 0.0145f, r = 0.003f, x = a - p * floorf(a / p) - 0.5f * p, e = fabsf(x) - hw, sg = x < 0.f ? -1.f : 1.f;
    if (e <= -r) { *dd = 0.f; return 0.f; }
    if (e < 0.f) { const float y = (e + r) / r, q = sqrtf(fmaxf(1.f - y * y, 0.f)); *dd = sg * y / fmaxf(q, 0.2f); return r * (1.f - q); }
    if (e < 0.0009f) { *dd = sg * 14.f; return r + (RIB_D - r) * e / 0.0009f; }
    *dd = 0.f; return RIB_D;
}
// How much of a light a place z deep at a sees past the ribs beside it: la along the wall towards it, ln out of it.
__device__ float rib_vis(const int mat, const float a, const float z, const float la, const float ln) {
    if (ln <= 0.f) return 0.f;
    if (z < 1e-4f) return 1.f;
    const float k = fminf(fmaxf(la / ln, -14.f), 14.f), il = 1.f / sqrtf(1.f + k * k);
    float w = 0.f, dd;
    for (int i = 1; i <= 16; ++i) {
        const float up = z * (i / 16.f);
        w = fmaxf(w, ((z - up) - rib(mat, a + k * up, &dd)) * il / (up + 0.0012f));
    }
    return smooth(0.30f, 0.f, w);
}
// (called, not copied in: it is large, used in a dozen places, and only the pre-pass's: builds are far quicker)
__device__ __noinline__ void fp_matl(const int mat, float a, float b, const float3 ta, const float3 tb, const float var,
                        const float* __restrict__ FP, const unsigned seed, float3* alb, float3* n, float* gloss, FpX* fx)
{
    const int sl = scan_of(mat);
    if (sl >= 0 && SCN[sl].A) {
        const ScanT S = SCN[sl];
        float px = FP[FP_PXM] > 0.f ? FP[FP_PXM] : 0.001f;
        float3 nw = norm3(cross3(ta, tb));                       // (the face as built: out of it, whichever way its a runs)
        if (dot3(nw, *n) < 0.f) nw = mul3(nw, -1.f);
        {   const float* C = FP - FP_AT;                         // (seen aslant a pixel covers more of it: the mean of its two ways)
            px *= rsqrtf(fmaxf(fabsf(dot3(nw, norm3(f3(-C[0], FP[FP_FY] - C[1], -C[2])))), 0.25f)); }
        const float is = 1.f / S.size, lod = log2f(fmaxf(px * is * 2048.f, 1.f)) - 0.25f;
        const bool ribs = mat == 29 || mat == 30;
        const float al = a - 37.f * floorf(a / 37.f);             // (a room's corner: along the wall from it)
        const bool foot = ribs && b < 0.11f;                      // (a skirting, plain)
        const float ji = mat == 29 ? al - 1.30f * floorf(al / 1.30f + 0.5f) : 1.f;
        const bool inlay = ribs && al > 0.4f && fabsf(ji) < 0.0045f;   // (a line of brass let in between two slabs)
        float rz = 0.f, rd = 0.f, slat = 0.f;
        if (ribs && !foot && !inlay) {                            // where the eye's ray meets the ribs
            const float* C = FP - FP_AT;
            const float3 dv = f3(fx->px - C[0], fx->py - C[1], fx->pz - C[2]);
            const float dn = fmaxf(-dot3(dv, nw), 1e-4f), sa = dot3(dv, ta) / dn, sb = dot3(dv, tb) / dn;
            float lo = 0.f, hi = RIB_D;
            for (int i = 0; i <= 30; ++i) {
                const float z = RIB_D * (i / 30.f);
                if (z >= rib(mat, a + sa * z, &rd)) { hi = z; break; }
                lo = z;
            }
            for (int i = 0; i < 6 && hi > 0.f; ++i) { const float m = 0.5f * (lo + hi); if (m >= rib(mat, a + sa * m, &rd)) hi = m; else lo = m; }
            rz = hi; a += sa * rz; b += sb * rz;
            rib(mat, a, &rd);
            slat = floorf(a / 0.044f);
        }
        const float vo = mat == 8 ? 5.3f * var : 0.f;             // (each stone of a ring its own piece of the rock)
        const float so = mat == 30 ? 0.381966f * slat : 0.f;       // (each slat cut from its own place in the leaf)
        const float u = a * is + S.turn + vo + so, v = b * is + 0.37f * S.turn + 1.7f * vo + 1.7f * so;
        const float4 A = scan(S.A, u, v, lod), B = scan(S.B, u, v, lod);
        float3 c = f3(A.x * A.x * (S.r / 65025.f), A.y * A.y * (S.g / 65025.f), A.z * A.z * (S.b / 65025.f));
        float nx = B.x * (1.f / 127.5f) - 1.004f, ny = B.y * (1.f / 127.5f) - 1.004f;
        const float nz = sqrtf(fmaxf(1.f - nx * nx - ny * ny, 0.06f)), h = B.z * (1.f / 255.f);
        // under a pixel's size of the scan: grit of its own, so that a close look has something to it
        if (px < 0.0012f) { float gx, gy; const float g = vnoise_g(a * 900.f + 3.f * h, b * 900.f, seed + 811u, &gx, &gy); nx -= 0.10f * gx; ny -= 0.10f * gy; c = mul3(c, 0.93f + 0.14f * g); }
        // Its own relief shades it: from here towards the fire over the heights beside it (where the light comes low
        // over the face a joint is black, a proud brick throws a shadow), and how shut in the spot is all round.
        float jf = 1.f;
        const float3 L = f3(fx->px * 0.35f, 0.24f, ribs ? 1.2f : 0.f), dl = sub3(L, f3(fx->px, fx->py, fx->pz));   // (a room's walls: what comes back from in front)
        const float la = dot3(dl, ta), lb = dot3(dl, tb), ln = dot3(dl, nw), lt = sqrtf(la * la + lb * lb + 1e-9f);
        if (S.relief > 0.f) {
            const float ka = la / lt, kb = lb / lt, el = fmaxf(ln, 0.f) / lt, soft = 0.10f / sqrtf(dot3(dl, dl)) + 0.05f;
            float worst = -1e9f, t = 0.0022f;
            for (int i = 0; i < 7; ++i) {
                const float hh = scan(S.B, u + ka * t * is, v + kb * t * is, fmaxf(lod, log2f(t * is * 2048.f * 0.35f))).z * (1.f / 255.f);
                worst = fmaxf(worst, (hh - h) * S.relief / t);
                t *= 1.55f;
            }
            jf = smooth(-soft, soft, el - worst);
            const float hm = scan(S.B, u, v, log2f(0.028f * is * 2048.f)).z * (1.f / 255.f);
            fx->cav = fminf(fmaxf(1.f - 34.f * S.relief * (hm - h), 0.35f), 1.f);
        } else fx->cav = 1.f;
        fx->jf = 0.16f + 0.84f * jf;
        c = mul3(c, 0.45f + 0.55f * fx->cav);
        *alb = c; *gloss = 0.035f; fx->rough = fminf(fmaxf(0.25f + 0.75f * B.w * (1.f / 255.f), 0.35f), 1.f); fx->metal = 0.f;
        fx->raw = 0.f; fx->mm = 0.f; fx->jD = 0.f;
        *n = norm3(add3(mul3(*n, nz), add3(mul3(ta, nx), mul3(tb, ny))));
        if (ribs) {
            *n = norm3(add3(*n, mul3(ta, rd)));
            const float shut = rz / RIB_D;
            fx->cav *= 1.f - (mat == 29 ? 0.45f : 0.80f) * shut;
            fx->jf *= 0.15f + 0.85f * rib_vis(mat, a, rz, la, ln);
            *gloss = 0.045f; fx->rough = mat == 29 ? 0.42f : 0.40f;
            if (mat == 30 && shut > 0.93f) { *alb = f3(0.012f, 0.011f, 0.010f); *gloss = 0.f; fx->rough = 1.f; }     // the felt
            if (foot) { *alb = mul3(*alb, mat == 29 ? 0.7f : 1.f); fx->cav *= 0.4f + 0.6f * smooth(0.f, 0.004f, fabsf(b - 0.11f)); }
            if (inlay) {
                *alb = f3(0.42f, 0.27f, 0.085f); *gloss = 0.7f; fx->rough = 0.28f; fx->metal = 1.f;
                fx->cav = 0.45f + 0.55f * smooth(0.0045f, 0.0030f, fabsf(ji));
                *n = norm3(add3(nw, mul3(ta, 40.f * ji)));
            }
            fx->rz = rz; fx->ra = a; fx->rm = mat; fx->rt = ta; fx->rn = nw;
        }
        return;
    }
    fx->jf = 1.f;
    float3 c = f3(0.05f, 0.05f, 0.05f);
    float gl = 0.f, rough = 1.f, metal = 0.f, cav = 1.f, id, jm, fa, fb, ba, bb, sp;
    const bool hb = mat == 26 || mat == 27;                      // (the brick hearth's own: its wall, its floor)
    const bool brick = mat == 0 || mat == 19 || mat == 2 || hb;  // (0 brick, 19 the same laid flat, 2 firebrick: tight joints)
    Brk bk; bk.D = 0.f; bk.mm = 0.f; bk.raw = 0.f;
    if (brick) {
        const BrkP m0 = {0.225f, 0.075f, 0.5f, 0.06f, 0.0105f, 0.0048f, 0.0034f, 0.0022f, 0.0017f, 0.08f, 0.50f, 0.040f, 1.0f};
        const BrkP m19 = {0.225f, 0.1085f, 0.5f, 0.06f, 0.0090f, 0.0032f, 0.0050f, 0.0016f, 0.0014f, 0.03f, 0.45f, 0.035f, 1.3f};
        const BrkP m2 = {0.23f, 0.076f, 0.5f, 0.03f, 0.0060f, 0.0028f, 0.0028f, 0.0009f, 0.0009f, 0.05f, 0.35f, 0.025f, 0.7f};
        const BrkP m26 = {0.225f, 0.075f, 0.5f, 0.06f, 0.0100f, 0.0045f, 0.0068f, 0.0020f, 0.0010f, 0.02f, 0.45f, 0.014f, 0.85f};
        const BrkP m27 = {0.225f, 0.1085f, 0.5f, 0.06f, 0.0090f, 0.0040f, 0.0078f, 0.0016f, 0.0011f, 0.02f, 0.45f, 0.018f, 1.0f};
        // a pixel's size on this face (m): at the fire's distance it is the trace's own (FP_PXM: the picture's, or
        // the output's for the detail layer), and longer where the face is seen aslant (the mean of its two ways)
        float px = FP[FP_PXM];
        if (px > 0.f) {
            const float* C = FP - FP_AT;
            const float3 vd = norm3(f3(-C[0], FP[FP_FY] - C[1], -C[2]));
            px *= rsqrtf(fmaxf(fabsf(dot3(norm3(cross3(ta, tb)), vd)), 0.45f));
        }
        fp_brick(a, b, mat == 0 ? m0 : mat == 19 ? m19 : mat == 26 ? m26 : mat == 27 ? m27 : m2, seed + (mat == 2 ? 213u : 101u), &id, &fa, &fb, &ba, &bb, &bk, px);
        jm = bk.mm; sp = bk.raw;
    } else fp_height(mat, a, b, var, seed, &id, &jm, &fa, &fb, &ba, &bb, &sp);
    const float tex = brick ? 0.5f : fbm(a * 40.f, b * 40.f, seed + 102u);
    const float big = 0.25f + 0.5f * vnoise(a * 2.3f, b * 2.3f, seed + 105u);         // the wall's own patches, over many blocks
    const unsigned ib = (unsigned)(id * 65535.f);
    const float i2 = hash1(ib, seed + 14u);
    if (hb) {
        // The brick hearth's own brick (owner, 23 Dec: "they just look utterly cgi"; 22 Dec: "fairly chromatically
        // homogenous", "not variation for the sake of it").  Photographs of fireboxes lit by their own fire: one
        // batch, so a brick differs from the next by a few per cent; within its face the clay is mottled, sanded and
        // specked, and that is what the eye finds.  The lime mortar is paler than the brick and lies nearly flush: a
        // joint is a soft change of tone, never a dark line round each brick.  Soot and ash over both: the hearth's
        // own branch in pile_sample.
        const float h1 = hash1(ib, seed + 15u), h3 = hash1(ib, seed + 17u);
        float3 b0 = mix3(f3(0.200f, 0.084f, 0.053f), f3(0.178f, 0.080f, 0.058f), i2);
        b0 = mix3(b0, f3(0.118f, 0.062f, 0.050f), 0.75f * smooth(0.90f, 0.985f, h1));       // (the odd one fired darker)
        b0 = mul3(b0, 0.91f + 0.18f * h3);
        const float mot = fbm(a * 34.f + 7.f * id, b * 34.f, seed + 120u);                    // (its mottle, 3 cm)
        const float mv = (0.68f + 0.64f * mot) * (0.75f + 0.26f * bk.g1 + 0.24f * bk.g2) * (0.90f + 0.20f * big);
        c = f3(b0.x * mv * (0.92f + 0.16f * mot), b0.y * mv, b0.z * mv * (1.08f - 0.16f * mot));    // (yellower where it fired paler)
        c = mix3(c, f3(0.028f, 0.025f, 0.025f), 0.65f * fmaxf(-bk.spk, 0.f));
        c = mix3(c, f3(0.34f, 0.30f, 0.24f), 0.45f * fmaxf(bk.spk, 0.f));
        c = mul3(c, 1.f - 0.40f * bk.pit);
        c = mix3(c, mul3(f3(0.215f, 0.098f, 0.060f), 0.75f + 0.5f * bk.g2), 0.15f * bk.raw);  // (a broken face: the clay under)
        // (the pointing is smeared up over the worn arris here and there: no two joints the same width, their edges ragged)
        // (23 Dec, early: the joints set back 4.5 mm, not 1.6, the smears a half, the mortar a quarter darker.  At 1:1
        // the flush pale pointing read as flat paint with ragged edges, the wall as a print of one; set back, each brick
        // stands as a brick, its arrises catching the low firelight)
        const float sm = fbm(a * 70.f + 3.f * id, b * 70.f, seed + 121u), th = 0.35f * smooth(0.42f, 0.78f, sm);
        const float mm = fmaxf(bk.mm, th > 0.04f ? smooth(th, th - 0.22f, bk.edge) * (1.f - bk.raw) : 0.f);
        const float3 mc = mul3(mix3(f3(0.172f, 0.158f, 0.137f), f3(0.225f, 0.208f, 0.180f), bk.blot), 0.50f + 0.50f * bk.g2);
        c = mix3(c, mc, mm);
        cav = 1.f - 0.20f * mm - (1.f - mm) * (0.5f * bk.pit + 0.12f * (1.f - bk.edge));
        rough = 0.94f - 0.1f * bk.raw;
    } else if (brick) {                                          // brick: no two alike
        const float h1 = hash1(ib, seed + 15u), h2 = hash1(ib, seed + 16u), h3 = hash1(ib, seed + 17u);
        float3 b0, rawc;
        if (mat == 2) {                                          // firebrick: buff, some burnt browner
            b0 = mix3(f3(0.34f, 0.26f, 0.16f), f3(0.31f, 0.215f, 0.135f), i2);
            b0 = mul3(mix3(b0, f3(0.21f, 0.14f, 0.095f), 0.8f * smooth(0.70f, 0.95f, h1)), 0.70f + 0.5f * h3);
            rawc = mul3(mix3(b0, f3(0.40f, 0.31f, 0.19f), 0.5f), 1.25f);
        } else {                                                 // reds, orange to plum; the odd one burnt blue-black, or underfired pale
            b0 = mix3(f3(0.240f, 0.092f, 0.052f), f3(0.150f, 0.056f, 0.040f), i2);
            b0 = mix3(b0, f3(0.105f, 0.062f, 0.056f), 0.8f * smooth(0.50f, 0.85f, h1));
            b0 = mix3(b0, f3(0.052f, 0.044f, 0.047f), smooth(0.86f, 0.96f, id));
            b0 = mix3(b0, f3(0.27f, 0.165f, 0.095f), 0.7f * smooth(0.90f, 1.0f, h2));
            b0 = mul3(b0, 0.62f + 0.68f * h3);
            rawc = mul3(mix3(b0, f3(0.26f, 0.11f, 0.06f), 0.5f), 1.3f);
        }
        // across its own face: a kiss mark where the next one lay on it in the kiln, burnt patches, its grain, flecks
        const float kt = 6.2832f * hash1(ib, seed + 18u), kd = 3.f * fa * cosf(kt) + fb * sinf(kt) - 0.5f * (h2 - 0.5f);
        const float kiss = hash1(ib, seed + 19u) < 0.30f ? smooth(0.26f, 0.16f, fabsf(kd)) * (h1 > 0.5f ? 0.30f : -0.26f) : 0.f;
        c = mul3(b0, (1.f + kiss) * (0.66f + 0.40f * bk.g1 + 0.28f * bk.g2) * (0.74f + 0.52f * bk.blot) * (0.85f + 0.3f * big));
        c = mix3(c, f3(0.030f, 0.027f, 0.027f), 0.6f * fmaxf(-bk.spk, 0.f));
        c = mix3(c, f3(0.36f, 0.31f, 0.24f), 0.4f * fmaxf(bk.spk, 0.f));
        c = mul3(c, 1.f - 0.6f * bk.pit);
        c = mix3(c, mul3(rawc, 0.7f + 0.6f * bk.g2), 0.4f * bk.raw);                            // (a broken face: raw)
        c = mul3(c, 1.f + 0.4f * bk.edge * (1.f - bk.edge) * (1.f - bk.raw));                   // (its arris, rubbed)
        // lime mortar: sand in it, dirty (only where mortar is: the arris is brick)
        c = mix3(c, mul3(mix3(f3(0.17f, 0.155f, 0.135f), f3(0.255f, 0.235f, 0.20f), 0.35f + 0.4f * bk.blot), 0.76f + 0.48f * bk.g2), bk.mm);
        cav = 1.f - 0.50f * bk.mm - (1.f - bk.mm) * (0.5f * bk.pit + 0.25f * (1.f - bk.edge));
        rough = 0.94f - 0.1f * bk.raw;
    } else if (mat == 1) {                                       // dressed stone in big courses
        const float stain = fbm(a * 3.f, b * 3.f, seed + 212u);
        c = mul3(mix3(f3(0.31f, 0.28f, 0.225f), f3(0.29f, 0.25f, 0.19f), i2), (0.74f + 0.4f * id) * (0.65f + 0.55f * tex) * (0.6f + 0.65f * stain));
        c = mix3(c, mul3(f3(0.13f, 0.12f, 0.105f), 0.6f + 0.6f * tex), 0.85f * jm);
        cav = 1.f - 0.6f * jm;
    } else if (mat == 3) {                                       // cast iron, black-leaded: a dull graphite shine, brushed on
        const float brush = fbm(a * 14.f, b * 90.f, seed + 333u);
        c = mul3(f3(0.030f, 0.030f, 0.033f), 0.7f + 0.6f * tex);
        gl = 0.13f * (0.6f + 0.8f * brush); rough = 0.56f + 0.2f * (tex - 0.5f); metal = 0.3f;
    } else if (mat == 4) {                                       // glazed tiles: the glaze runs off the relief and pools
        const float hr = fp_tile_h2(fa, fb);                     // in the hollows (paler on the one, deeper in the other)
        ba -= (1.f - jm) * 0.0026f * (fp_tile_h2(fa + 0.0015f / 0.1524f, fb) - hr) / 0.0015f;
        bb -= (1.f - jm) * 0.0026f * (fp_tile_h2(fa, fb + 0.0015f / 0.1524f) - hr) / 0.0015f;
        c = mul3(f3(FP[FP_TINT], FP[FP_TINT + 1], FP[FP_TINT + 2]), (0.50f + 0.75f * fminf(hr, 1.3f)) * (0.8f + 0.4f * id));
        c = mix3(c, mul3(f3(0.34f, 0.25f, 0.10f), 0.8f + 0.4f * id), 0.35f * smooth(0.5f, 1.2f, hr));
        float f1, f2, vid, ox, oy;                               // (the glaze is crazed: a net of fine dark lines)
        voro(a * 95.f, b * 95.f, seed + 223u + ib, &f1, &f2, &vid, &ox, &oy);
        c = mul3(c, 1.f - 0.25f * (1.f - smooth(0.f, 0.045f, f2 - f1)) * smooth(0.35f, 0.7f, big));
        c = mix3(c, f3(0.035f, 0.031f, 0.027f), jm);
        ba += 0.022f * (id - 0.5f); bb += 0.022f * (i2 - 0.5f);          // (each set a hair out of true)
        gl = 0.06f * (1.f - jm); rough = 0.10f; cav = 1.f - 0.6f * jm;
    } else if (mat == 5) {                                       // white marble, polished
        // (statuary marble: all but white, clouded, with a few faint grey veins that run one way and fray)
        const float w1 = fbm(a * 2.2f, b * 2.2f, seed + 231u), w2 = fbm(a * 2.2f + 5.f, b * 2.2f + 3.f, seed + 232u);
        const float q = (a * 0.8f + b * 0.6f) * 2.6f + 3.2f * w1;
        const float v1 = fabsf(2.f * fbm(q, (b * 0.8f - a * 0.6f) * 0.7f + 1.5f * w2, seed + 233u) - 1.f);
        const float vein = smooth(0.14f, 0.f, v1) * smooth(0.35f, 0.7f, w2) * (0.5f + 0.5f * tex);
        const float cloud = fbm(a * 6.f + 3.f * w2, b * 6.f + 3.f * w1, seed + 234u);
        c = mix3(mul3(f3(0.74f, 0.72f, 0.68f), 0.74f + 0.26f * cloud), f3(0.42f, 0.43f, 0.45f), 0.55f * vein);
        gl = 0.05f; rough = 0.16f + 0.10f * smooth(0.4f, 0.8f, big);
    } else if (mat == 6) {                                       // flagstones
        const float worn = fbm(a * 6.f, b * 6.f, seed + 242u);
        c = mul3(mix3(f3(0.215f, 0.20f, 0.175f), f3(0.19f, 0.185f, 0.18f), i2), (0.65f + 0.5f * id) * (0.6f + 0.6f * tex) * (0.7f + 0.5f * worn));
        c = mix3(c, mul3(f3(0.07f, 0.065f, 0.06f), 0.6f + 0.6f * tex), 0.9f * jm);
        cav = 1.f - 0.6f * jm;
        gl = 0.04f * (1.f - jm); rough = 0.62f + 0.25f * (worn - 0.5f);    // (trodden smooth: a dull shine at a low look)
    } else if (mat == 7) {                                       // trodden earth; grass further from the fire
        const float m1 = fbm(a * 5.f, b * 5.f, seed + 251u), m2 = fbm(a * 23.f, b * 23.f, seed + 252u);
        const float g1 = fbm(a * 170.f, b * 170.f, seed + 203u), g2 = fbm(a * 170.f + 9.f, b * 170.f, seed + 204u);
        const float grass = smooth(0.85f, 1.5f, sqrtf(a * a + b * b) + 0.7f * (m1 - 0.5f)) * smooth(0.3f, 0.55f, m2);
        c = mul3(f3(0.155f, 0.115f, 0.078f), (0.5f + 0.9f * m1) * (0.6f + 0.8f * g1));
        // (round the fire the ground is burnt: grey ash and black char trodden in)
        const float burnt = smooth(0.95f, 0.45f, sqrtf(a * a + b * b) + 0.5f * (m1 - 0.5f));
        c = mix3(c, mul3(f3(0.10f, 0.095f, 0.09f), 0.4f + 1.1f * m2), 0.75f * burnt);
        c = mix3(c, mul3(f3(0.045f, 0.075f, 0.022f), 0.5f + 1.0f * g2), 0.85f * grass);
        const float peb = id > 0.80f ? smooth(0.22f, 0.13f, jm) : 0.f;                             // small stones
        c = mix3(c, mul3(f3(0.19f, 0.175f, 0.155f), (0.5f + 0.8f * i2) * (0.7f + 0.6f * g1)), 0.7f * peb * (1.f - grass));
        // (grass: blades, each its own lean; twigs and dead leaves lie about)
        ba += 1.6f * grass * (vnoise(a * 260.f, b * 60.f, seed + 254u) - 0.5f);
        bb += 1.0f * grass * (vnoise(a * 70.f, b * 240.f, seed + 255u) - 0.5f);
        const float leaf = smooth(0.80f, 0.86f, vnoise(a * 21.f, b * 15.f, seed + 259u)) * (1.f - burnt);
        c = mix3(c, mul3(f3(0.20f, 0.11f, 0.04f), 0.5f + i2), 0.7f * leaf);
        cav = 0.75f + 0.5f * (m2 - 0.5f);
    } else if (mat == 8) {                                       // a field stone: speckled, lichen on it, cracked
        const float sp = fbm(a * 150.f, b * 150.f, seed + 261u), bl = fbm(a * 9.f + 7.f * var, b * 9.f, seed + 262u);
        c = mul3(mix3(f3(0.34f, 0.315f, 0.28f), f3(0.27f, 0.25f, 0.24f), var), (0.6f + 0.5f * var) * (0.5f + 0.6f * bl) * (0.75f + 0.5f * sp));
        c = mix3(c, mul3(f3(0.10f, 0.12f, 0.06f), 0.6f + 0.8f * tex), 0.35f * smooth(0.60f, 0.78f, fbm(a * 23.f, b * 23.f + 3.f * var, seed + 263u)));
        c = mul3(c, 1.f - 0.22f * jm);
        cav = 1.f - 0.25f * jm; rough = 0.85f;
    } else if (mat == 9) {                                       // polished steel
        c = mul3(f3(0.20f, 0.20f, 0.21f), 0.9f + 0.2f * tex); gl = 0.55f; rough = 0.22f; metal = 1.f;
    } else if (mat == 10) {                                      // brass
        c = mul3(f3(0.42f, 0.27f, 0.085f), 0.9f + 0.2f * tex); gl = 0.75f; rough = 0.2f; metal = 1.f;
    } else if (mat == 11) {                                      // a plastered wall, limewashed
        c = mul3(f3(0.36f, 0.34f, 0.30f), (0.85f + 0.3f * fbm(a * 4.f, b * 4.f, seed + 271u)) * (0.9f + 0.2f * tex));
        rough = 0.9f;
    } else if (mat == 12) {                                      // black slate or marble, polished
        const float v1 = fabsf(2.f * fbm(a * 4.f + 2.f * tex, b * 4.f, seed + 281u) - 1.f);
        c = mix3(mul3(f3(0.028f, 0.028f, 0.030f), 0.8f + 0.4f * tex), f3(0.25f, 0.25f, 0.24f), 0.5f * smooth(0.05f, 0.f, v1));
        gl = 0.05f; rough = 0.14f + 0.12f * smooth(0.4f, 0.8f, big);
    } else if (mat == 13) {                                      // hearth tiles: red and black quarries on the diagonal
        const float s = 0.108f, ar = 0.70711f * (a + b), br = 0.70711f * (b - a);
        const int ia = (int)floorf(ar / s), ibv = (int)floorf(br / s);
        // (trodden and swept for years: the red is dulled, ash lies in the joints and the tiles' pits)
        const float worn = fbm(a * 9.f, b * 9.f, seed + 292u), dust = smooth(0.45f, 0.75f, fbm(a * 3.1f, b * 3.1f, seed + 293u));
        c = ((ia + ibv) & 1) ? mul3(f3(0.30f, 0.105f, 0.055f), (0.75f + 0.5f * id) * (0.7f + 0.5f * tex))
                             : mul3(f3(0.055f, 0.045f, 0.042f), 0.75f + 0.5f * id);
        c = mix3(c, f3(0.16f, 0.15f, 0.135f), 0.9f * jm);
        c = mix3(c, f3(0.20f, 0.19f, 0.175f), 0.22f * dust * (0.4f + 0.6f * tex));
        ba += 0.030f * (id - 0.5f); bb += 0.030f * (i2 - 0.5f);          // (each bedded a hair out of true)
        gl = 0.045f * (1.f - jm) * (1.f - 0.6f * dust); rough = 0.30f + 0.3f * (worn - 0.5f) + 0.25f * dust; cav = 1.f - 0.5f * jm;
    } else if (mat == 14) {                                      // wrought iron: hammered, scaled, a little rust
        const float rust = smooth(0.55f, 0.75f, fbm(a * 30.f + 11.f * var, b * 30.f, seed + 301u));
        c = mix3(mul3(f3(0.026f, 0.024f, 0.023f), 0.7f + 0.6f * tex), f3(0.075f, 0.036f, 0.018f), 0.6f * rust);
        gl = 0.14f * (1.f - rust); rough = 0.55f + 0.3f * rust; metal = 0.4f;
    } else if (mat == 15) {                                      // painted joinery: old cream gloss, yellowed, rubbed
        const float age = fbm(a * 2.f, b * 3.f, seed + 311u), streak = fbm(a * 55.f, b * 2.5f, seed + 314u);
        c = mul3(f3(0.50f, 0.46f, 0.38f), (0.80f + 0.30f * age) * (0.92f + 0.16f * streak) * (0.95f + 0.1f * tex));
        gl = 0.045f; rough = 0.34f + 0.2f * (age - 0.5f);
    } else if (mat == 16) {                                      // Siena marble: yellow, clouded, veined violet and white
        const float w1 = fbm(a * 3.1f, b * 3.1f, seed + 321u), w2 = fbm(a * 3.1f + 4.f, b * 3.1f + 7.f, seed + 322u);
        const float v1 = fabsf(2.f * fbm(a * 5.f + 2.5f * w1, b * 5.f + 2.5f * w2, seed + 323u) - 1.f);
        const float cloud = fbm(a * 9.f + 2.f * w2, b * 9.f + 2.f * w1, seed + 324u);
        c = mul3(f3(0.56f, 0.36f, 0.115f), 0.7f + 0.5f * cloud);
        c = mix3(c, f3(0.20f, 0.12f, 0.11f), 0.7f * smooth(0.10f, 0.f, v1) * smooth(0.3f, 0.6f, w2));
        c = mix3(c, f3(0.66f, 0.60f, 0.50f), 0.5f * smooth(0.62f, 0.8f, w1));
        gl = 0.05f; rough = 0.16f;
    } else if (mat == 17) {                                      // a damask paper: the figure a satin on a matt ground
        const float fade = 0.85f + 0.3f * fbm(a * 1.3f, b * 1.3f, seed + 353u);
        c = mul3(mix3(f3(0.040f, 0.062f, 0.040f), f3(0.074f, 0.105f, 0.060f), jm), fade * (0.9f + 0.2f * tex));
        gl = 0.04f * jm; rough = 0.5f;
    } else if (mat == 18) {                                      // mahogany, French polished: the figure runs with b
        const float wv = fbm(a * 2.1f, b * 0.9f, seed + 362u);
        const float gr = fbm(a * 34.f + 5.f * wv, b * 1.4f, seed + 363u), fig = 0.5f + 0.5f * sinf(gr * 21.f + 9.f * wv);
        const float pore = fbm(a * 420.f, b * 12.f, seed + 361u);
        c = mul3(mix3(f3(0.095f, 0.034f, 0.015f), f3(0.165f, 0.064f, 0.026f), 0.25f + 0.75f * fig * (0.5f + 0.5f * gr)), 0.82f + 0.36f * pore);
        gl = 0.05f; rough = 0.30f + 0.12f * (wv - 0.5f);
    }
    if (mat == 20) {                                             // oak boards, oiled: running with b, 19 cm wide
        const float bw = 0.19f, q = a / bw, bi = floorf(q), fq = q - bi;
        const float off = hash1((int)bi, 7, seed + 700u) * 3.1f, bl = 1.4f + 1.2f * hash1((int)bi, 8, seed + 701u);
        const float qb = (b + off) / bl, bj = floorf(qb), fb2 = qb - bj;
        const float tone = hash1((int)bi, (int)bj, seed + 702u);
        const float g1 = fbm(a * 40.f + 3.f * tone, b * 2.4f, seed + 703u), g2 = fbm(a * 160.f, b * 7.f, seed + 704u);
        c = mul3(mix3(f3(0.20f, 0.12f, 0.062f), f3(0.33f, 0.215f, 0.12f), 0.3f + 0.5f * tone), 0.62f + 0.55f * g1 + 0.18f * (g2 - 0.5f));
        const float seam = fminf(fminf(fq, 1.f - fq) * bw, fminf(fb2, 1.f - fb2) * bl);
        c = mul3(c, 0.35f + 0.65f * smooth(0.0006f, 0.0022f, seam));
        cav = 0.5f + 0.5f * smooth(0.0006f, 0.0022f, seam);
        gl = 0.06f; rough = 0.42f + 0.15f * g1; metal = 0.f;
    } else if (mat == 21) {                                      // black steel, stove-enamelled: a satin sheen
        c = mul3(f3(0.026f, 0.026f, 0.028f), 0.9f + 0.2f * fbm(a * 9.f, b * 9.f, seed + 710u));
        gl = 0.06f; rough = 0.5f + 0.08f * (fbm(a * 60.f, b * 60.f, seed + 711u) - 0.5f); metal = 0.25f;
    } else if (mat == 22) {                                      // micro-cement, trowelled: a warm dark grey
        // (no boards, no grid, nothing that repeats inside a picture: clouds a metre and a hand across where the
        // coats lie thicker, the trowel's sweeps, burnished where it was pressed hardest, and a fine grain; a shadow
        // gap at the floor, where the wall stops short of it)
        const float wa = a + 0.35f * fbm(a * 0.7f, b * 0.7f, seed + 725u), wb = b + 0.35f * fbm(a * 0.7f + 5.f, b * 0.7f, seed + 726u);
        const float m1 = fbm(wa * 0.9f, wb * 0.9f, seed + 721u), m2 = fbm(wa * 3.1f, wb * 3.1f, seed + 722u);
        float sw = 0.f;
        for (int k = 0; k < 3; ++k) {                            // the sweeps: arcs, each patch its own way
            const float th = 6.2832f * hash1((int)floorf(wa * 2.2f + 0.37f * k), (int)floorf(wb * 2.2f + 0.61f * k), seed + 727u + k);
            const float pa = wa * cosf(th) + wb * sinf(th), pb = -wa * sinf(th) + wb * cosf(th);
            sw += fbm(pa * 2.5f + 11.f * k, pb * 14.f, seed + 728u + k);
        }
        sw = sw / 3.f - 0.5f;
        const float g = fbm(a * 260.f, b * 260.f, seed + 723u);
        c = mul3(f3(0.265f, 0.245f, 0.225f), (0.82f + 0.26f * (m1 - 0.5f) + 0.12f * (m2 - 0.5f)) * (1.f + 0.07f * sw) * (0.96f + 0.08f * g));
        const float burn = smooth(0.08f, 0.22f, sw + 0.1f * (m2 - 0.5f));
        gl = 0.022f + 0.03f * burn; rough = 0.62f - 0.2f * burn; metal = 0.f;
        if (b < 0.014f) { c = mul3(c, 0.08f); gl = 0.f; cav = 0.3f; }
    } else if (mat == 28) {                                      // soot on glass: a brown-black film
        c = f3(0.011f, 0.009f, 0.008f); gl = 0.f; rough = 1.f; metal = 0.f;
    } else if (mat == 25) {                                      // an old oak beam, adzed: grain and shakes along it (a)
        const float g = fbm(a * 1.6f, b * 38.f, seed + 740u), g2 = fbm(a * 7.f, b * 160.f, seed + 741u);
        const float shake = smooth(0.035f, 0.f, fabsf(sinf(b * 23.f + 2.5f * fbm(a * 0.8f, b * 2.f, seed + 742u)))) * smooth(0.45f, 0.7f, fbm(a * 2.f, b * 9.f, seed + 743u));
        const float adze = 0.5f + 0.5f * cosf(a * 26.f + 4.f * fbm(a * 3.f, b * 5.f, seed + 744u));
        c = mul3(f3(0.15f, 0.10f, 0.062f), (0.55f + 0.6f * g + 0.25f * (g2 - 0.5f)) * (0.85f + 0.15f * adze) * (1.f - 0.75f * shake));
        cav = 1.f - 0.6f * shake;
        gl = 0.02f; rough = 0.8f; metal = 0.f;
    } else if (mat == 24) {                                      // a window at nightfall: the snow's blue under a dark sky
        // (a along the glass, b up it: snow falling away to a line of spruce, the blue hour's sky over them)
        const float hor = -0.05f + 0.10f * (fbm(a * 1.3f, 0.f, seed + 730u) - 0.5f) - 0.06f * a;
        const float3 sky = mix3(f3(0.20f, 0.27f, 0.45f), f3(0.05f, 0.07f, 0.16f), smooth(0.2f, 1.6f, b));
        const float3 snow = mul3(f3(0.52f, 0.62f, 0.82f), 0.75f + 0.25f * fbm(a * 6.f, b * 18.f, seed + 731u));
        // (a far ridge, pale in the haze; then two rows of spruce, ragged, snow caught in them: the far row small and grey)
        const float ridge = hor + 0.30f + 0.22f * fbm(a * 0.9f + 3.f, 0.f, seed + 734u) + 0.10f * fbm(a * 3.f, 1.f, seed + 735u);
        c = b < hor ? snow : sky;
        if (b >= hor && b < ridge) c = mix3(f3(0.30f, 0.37f, 0.55f), sky, 0.45f * smooth(hor, ridge, b));
        for (int layer = 0; layer < 2; ++layer) {
            const float sc = layer == 0 ? 6.f : 2.8f;
            const float ta_ = a * sc + 17.f * layer, ti = floorf(ta_), tf = (ta_ - ti - 0.5f) / sc;
            const float hh = (layer == 0 ? 0.30f : 0.80f) * (0.6f + 0.6f * hash1((int)ti, 5 + layer, seed + 732u));
            const float q = (b - hor + (layer == 0 ? -0.03f : 0.06f)) / hh;
            if (q > 0.f && q < 1.f && hash1((int)ti, 9 + layer, seed + 733u) < 0.85f) {
                const float wdt = (layer == 0 ? 0.055f : 0.15f) * (1.f - q) * (0.7f + 0.5f * fbm(b * 70.f, ti * 3.1f, seed + 736u + layer));
                if (fabsf(tf) < wdt)
                    c = fbm(a * 110.f, b * 80.f, seed + 737u) > 0.68f ? mul3(snow, layer == 0 ? 0.5f : 0.42f)
                      : (layer == 0 ? f3(0.06f, 0.075f, 0.11f) : f3(0.012f, 0.018f, 0.022f));
            }
        }
        gl = 0.04f; rough = 0.04f; metal = 0.f;
    }
    *alb = c; *gloss = gl;
    fx->rough = fminf(fmaxf(rough, 0.04f), 1.f); fx->metal = metal; fx->cav = fminf(fmaxf(cav, 0.f), 1.f);
    fx->raw = bk.raw; fx->mm = bk.mm; fx->jD = 0.f;
    if (brick && bk.D > 0.f) {                                   // (in a joint: for the lights to shade it by)
        const float3 ax = add3(mul3(ta, bk.ax), mul3(tb, bk.ay));
        fx->jD = bk.D; fx->j1 = bk.d1; fx->j2 = bk.d2;
        fx->jx = ax.x; fx->jy = ax.y; fx->jz = ax.z; fx->nx = n->x; fx->ny = n->y; fx->nz = n->z;
    }
    *n = norm3(add3(*n, add3(mul3(ta, ba), mul3(tb, bb))));
}
// The brick hearth's own brick (owner, 22 Dec: "too flat and featureless, not enough texture"; "Bricks are fairly
// chromatically homogenous. But the bump maps/texture, etc. shouldn't be strictly uniform"; "some mild chromatic
// variation is fine, but not variation for the sake of it").  One batch's colour: a few per cent between bricks
// in value, hardly any in hue, the clay's own mottle and specks within each.  What differs is the relief: each
// face bowed or dished and out of true, its grain coarse or fine, pitted where the clay held air or grit (some
// bricks hardly at all, some badly), the odd crease from the mould, its arrises worn and knocked; the lime mortar
// raked back and sooty.  The fire's light is shadowed by the joint's lip (HbJ: the light loop's numbers).  flat:
// laid on the hearth.  Only the brick hearth calls it: the other places' brick is fp_matl's, as it was.
struct HbJ { float s, lip, dep; int ax; };      // ax: -1 not in a joint, 0 a perpend (across a), 1 a bed joint (across b)
__device__ void hb_brick(const float a, const float b, const bool flat, const unsigned seed,
                         float3* alb, float* sa, float* sb, float* cav, float* sp, HbJ* J)
{
    const float kbw = 0.225f, kbh = flat ? 0.1085f : 0.075f, kjw = 0.011f, kjd = flat ? 0.0045f : 0.0085f, krd = 0.0034f;   // (the floor's worn, its joints full of ash)
    // (the mason's own joint is drawn shallower than the shadow's: its profile and its mortar's lumps go by it)
    const Mas m = {kbw, kbh, 0.5f, 0.06f, kjw, 0.0040f, krd, 0.0024f, 0.0008f, 130.f, flat ? 0.04f : 0.05f};
    float id, jm, fa, fb, ga, gb, spl;
    fp_mason(a, b, m, seed + 101u, &id, &jm, &fa, &fb, &ga, &gb, &spl);
    const unsigned ib = (unsigned)(id * 65535.f);
    const float h1 = hash1(ib, seed + 31u), h2 = hash1(ib, seed + 32u), h3 = hash1(ib, seed + 33u), h4 = hash1(ib, seed + 34u);
    const float t = 1.f - jm;                                   // (1 on the face, 0 in the joint)
    float pit = 0.f;
    if (t > 0.f) {
        // its face bowed (most a little proud in the middle, some dished), a millimetre or so
        const float bow = (h1 - 0.3f) * 0.0018f * t, qa = 1.f - 4.f * fa * fa, qb = 1.f - 4.f * fb * fb;
        ga += bow * 8.f * fa / kbw * qb; gb += bow * 8.f * fb / kbh * qa;
        // its grain: each its own, coarse or fine (sand-struck, some more worn than others)
        const float gr = (0.25f + 1.8f * h2 * h2) * t;
        fp_grain(a + 7.f * id, b, 210.f, 0.00060f * gr, seed + 35u, &ga, &gb);
        fp_grain(0.6f * a + 0.8f * b, 0.8f * a - 0.6f * b + 5.f * id, 47.f, 0.0017f * gr, seed + 36u, &ga, &gb);
        fp_grain(a + 3.f * id, b, 11.f, 0.0025f * t, seed + 42u, &ga, &gb);                     // (and not flat: a hand-thrown clot)
        // a crease from the mould across the odd one, wandering
        if (h3 < 0.35f) {
            const float c0 = (h4 - 0.5f) * 0.5f + 0.12f * sinf(fa * (5.f + 6.f * h3) + 9.f * h4);
            const float dc = (fb - c0) * kbh, w = 0.0016f + 0.0012f * h4;
            const float g = expf(-dc * dc / (w * w));
            const float k = 0.00075f * (0.5f + h3) * t * smooth(0.5f, 0.3f, fabsf(fa));
            gb -= k * 2.f * dc / (w * w) * g;                      // (-dh/db of h = -k g)
        }
        // pits: where the clay held air or grit, sharp at the rim; many in some bricks, hardly any in others
        float f1, f2, vid, ox, oy;
        const float F = 85.f;
        const float wa = 0.22f * (vnoise(a * 330.f, b * 330.f, seed + 40u) - 0.5f), wb = 0.22f * (vnoise(a * 330.f + 5.f, b * 330.f, seed + 41u) - 0.5f);
        voro(a * F + 31.f * id + wa, b * F + wb, seed + 37u, &f1, &f2, &vid, &ox, &oy);     // (ragged, not round)
        const float dens = 0.015f + 0.16f * h4 * h4 * h4;
        if (vid < dens) {
            const float hv = hash1((unsigned)(vid * 65535.f), seed + 38u), r = 0.08f + 0.26f * hv * hv, u = f1 / r;
            if (u < 1.f) {
                const float dp = 0.0009f * (0.6f + 0.8f * vid / dens) * t, g = 4.f * dp * u * u * u / r * F / fmaxf(f1, 1e-4f);
                ga += g * ox; gb += g * oy;
                pit = (1.f - u * u * u * u) * t;
            }
        }
    }
    // One batch's colour: a few per cent apart in value, a touch browner or redder; the clay mottled and specked
    float tex = fbm(a * 40.f, b * 40.f, seed + 102u), sk = vnoise(a * 260.f, b * 260.f, seed + 39u);
    float3 c = mul3(mix3(f3(0.205f, 0.088f, 0.055f), f3(0.192f, 0.090f, 0.060f), h2), (0.955f + 0.09f * h1)
                    * (0.86f + 0.28f * tex) * (1.f - 0.18f * smooth(0.80f, 0.95f, sk)));
    c = mix3(c, mul3(f3(0.228f, 0.100f, 0.060f), 0.9f + 0.2f * tex), 0.4f * spl);           // (a spalled face: raw)
    c = mul3(c, 1.f - 0.35f * pit);                                                          // (dirt in the pits)
    c = mix3(c, mul3(f3(0.085f, 0.079f, 0.071f), 0.7f + 0.6f * tex), 0.92f * jm * jm);      // (lime mortar, grimy)
    *alb = c; *sa = ga; *sb = gb; *sp = spl;
    *cav = 1.f - 0.7f * jm - 0.4f * pit;
    // the joint's lip, for its shadow: where in the joint (s: from its middle, up or along), how wide, how deep
    J->ax = -1; J->s = 0.f; J->lip = 0.f; J->dep = 0.f;
    if (jm > 0.f) {
        const float ea = (0.5f - fabsf(fa)) * kbw, eb = (0.5f - fabsf(fb)) * kbh;
        const bool perp = ea < eb && eb > 0.5f * kjw;          // (where a perpend meets a bed joint, the bed joint runs on: its lip)
        const float wob = vnoise(a * 8.3f, b * 8.3f, seed + 102u) + 0.6f * vnoise(a * 31.f + 0.7f * b, b * 31.f, seed + 110u) - 0.8f;
        const float e = perp ? ea : eb, f = perp ? fa : fb;
        J->ax = perp ? 0 : 1;
        J->s = f > 0.f ? -e : e;                                 // (the joint's middle is at the block's edge)
        J->lip = 0.5f * kjw - 0.3f * kjw * wob + 0.6f * krd;
        J->dep = kjd * jm;
    }
}
// Is the light at L hidden from p by the place itself: the surround's front, the inner plate (all the way), the
// ironwork and the stones (nearly)?  -> the share of it that arrives.  A grate's floor is a grid of bars running
// back to front (GRIDP their pitch, GRIDW their width, GRIDT their depth; no pitch: a plate): it passes its open
// share, less as the light slants across the bars.  The bars' own shadows show only where the glow's size (GLOWS)
// seen through a gap from as far below the bars as the lit thing is, over the glow's height above them (GLOWH),
// is narrower than the gap: under a bed lying on its bars that is millimetres, and lower down it is an even light.
// (pm: the pieces that can stand between p and the fire at all, a bit each (fp_between): only they are looked at.
// Without it all of them, and of those the ones whose ball the way from p to L passes through.)
__device__ float fp_shadow_x(const float* __restrict__ FP, const float3 p, const float3 L, const unsigned* pm)
{
    const float3 dl = sub3(L, p);
    if (FP[FP_W2] < 1e3f) {
        const float z2 = FP[FP_Z2], z1 = FP[FP_Z1];
        if ((p.z - z2) * (L.z - z2) < 0.f) {
            const float s = (z2 - p.z) / dl.z;
            if (!fp_open(p.x + s * dl.x, p.y + s * dl.y, FP[FP_W2], FP[FP_H2], FP[FP_R2])) return 0.f;
        }
        if ((p.z - z1) * (L.z - z1) < 0.f) {
            const float s = (z1 - p.z) / dl.z;
            if (!fp_open(p.x + s * dl.x, p.y + s * dl.y, FP[FP_W1], FP[FP_H1], FP[FP_R1])) return 0.f;
        }
    }
    float share = 1.f;
    if (FP[FP_FY] < -1e-4f && p.y * L.y < 0.f) {
        const float s = -p.y / dl.y, x = p.x + s * dl.x, z = p.z + s * dl.z;
        if (fabsf(x) < FP[FP_BEDW] && z > FP[FP_BEDZ0] && z < FP[FP_BEDZ1]) {
            const float pch = FP[FP_GRIDP], gap = pch - FP[FP_GRIDW];
            if (pch < 1e-4f) return 0.f;
            const float open = fmaxf(gap - FP[FP_GRIDT] * fabsf(dl.x / dl.y), 0.f) / pch;
            const float q = x / pch, fx = fabsf(q - floorf(q) - 0.5f) * pch;
            const float sharp = fminf(fmaxf(1.f - FP[FP_GLOWS] * fminf(fabsf(p.y), fabsf(L.y)) / (FP[FP_GLOWH] * gap), 0.f), 1.f);
            share = open * (1.f - sharp) + sharp * (fx < 0.5f * gap && open > 0.f ? 1.f : 0.f);
            if (share < 1e-4f) return 0.f;
        }
    }
    // (a chimneypiece's marble, the pieces from NIN on, is all before the wall: nothing of it is between two
    // places behind the wall's face)
    const int nb = (int)FP[(p.z < FP[FP_Z2] && L.z < FP[FP_Z2]) ? FP_NIN : FP_NBOX];
    const float il = 1.f / fmaxf(dot3(dl, dl), 1e-12f);
    for (int w = 0; w < 3; ++w) {
        unsigned m = pm ? pm[w] : 0xffffffffu;
        while (m) {
            const int b = 32 * w + __ffs((int)m) - 1;
            m &= m - 1u;
            if (b >= nb) return share;
            float tt; float3 nn;
            const float* B = FP + FP_BOX + 8 * b;
            if (!pm) {
                const float3 oc = f3(B[0] - p.x, B[1] - p.y, B[2] - p.z);
                const float tq = fminf(fmaxf(dot3(oc, dl) * il, 0.f), 1.f);
                const float3 qv = sub3(oc, mul3(dl, tq));
                if (dot3(qv, qv) > B[3] * B[3] + B[4] * B[4] + B[5] * B[5]) continue;
            }
            const int sc = (int)B[7];
            if (sc % 10 == 6) {                                  // a slotted plate: what its slots let through
                if ((p.z - B[2]) * (L.z - B[2]) < 0.f) {
                    const float s = (B[2] - p.z) / dl.z, x = p.x + s * dl.x - B[0], y = p.y + s * dl.y - B[1];
                    if (fabsf(x) < B[3] && fabsf(y) < B[4]) {
                        if (fabsf(y) > B[4] - 0.014f) return 0.1f * share;
                        share *= fmaxf(0.001f * ((sc / 10) % 100) - 2.f * B[5] * fabsf(dl.x / dl.z), 0.f) / (0.001f * (sc / 1000));
                    }
                }
                continue;
            }
            if (fp_piece_hit(B, p, dl, 1.f, &tt, &nn)) return 0.1f * share;
        }
    }
    return share;
}
__device__ __forceinline__ float fp_shadow(const float* __restrict__ FP, const float3 p, const float3 L) {
    return fp_shadow_x(FP, p, L, (const unsigned*)0);
}
// A ROOM'S LAMPS: LMP 0-3, each {x, y, z, up (+) or down (-) x how much light (as the room's own is counted, at a
// metre), how wide its beam is (its slope at the edge)}.  A tube's light: full within its beam, its edge soft.  What a
// place gets of them, shaded by what stands between and by the ribs of its own wall.
#define NLMP 4
__device__ __noinline__ float fp_lamps(const float* __restrict__ FP, const float3 P, const float3 n, const float3 V, const float gl, const float ylum, const FpX& fx) {
    float sum = 0.f;
    for (int i = 0; i < NLMP; ++i) {
        const float* L = FP + FP_LMP + 5 * i;
        if (L[3] == 0.f) continue;
        const float3 dl = f3(L[0] - P.x, L[1] - P.y, L[2] - P.z);
        const float sg = L[3] > 0.f ? 1.f : -1.f, h = -sg * dl.y;                 // (how far along the beam)
        if (h <= 1e-3f) continue;
        const float w = sqrtf(dl.x * dl.x + dl.z * dl.z) / h, bm = smooth(1.25f * L[4], 0.55f * L[4], w);
        if (bm <= 0.f) continue;
        const float id2 = 1.f / (dot3(dl, dl) + 0.0016f);
        const float3 l = mul3(dl, sqrtf(id2));
        const float c = dot3(n, l);
        if (c <= 0.f) continue;
        float v = bm * fabsf(L[3]) * id2;
        if (fx.rz >= 0.f) v *= rib_vis(fx.rm, fx.ra, fx.rz, dot3(l, fx.rt), dot3(l, fx.rn));
        if (v < 1e-3f) continue;
        v *= fp_shadow(FP, add3(P, mul3(n, 0.002f)), f3(L[0], L[1], L[2]));
        float s = c;
        if (gl > 0.f) {                                          // (and its gleam off a polish)
            const float al = fx.rough * fx.rough, k = fminf(2.f / fmaxf(al * al, 1e-3f) - 2.f, 200.f), nh = fmaxf(dot3(n, norm3(add3(l, V))), 0.f);
            s += c * gl * (k + 8.f) * 0.125f * powf(nh, k) / fmaxf(ylum, 0.01f);
        }
        sum += v * s;
    }
    return sum * (0.35f + 0.65f * fx.cav);
}
// How much of a ball of flame (radius R at p + d) shows past one piece (not a slotted plate: fp_soft has those).
__device__ float fp_piece_soft(const float* __restrict__ B, const float3 p, const float3 d, const float R, const float len)
{
    const int shape = (int)B[7] % 10;
    if (shape == 9 || shape == 7) return 1.f;                    // (glass lets the light through)
    if (shape == 8) {                                            // (the hanging body: four rays, to the flame's middle and
        float th, v = 0.f; float3 nh;                            // its edge: the mouth's shadow has an edge as soft as it)
        #pragma unroll
        for (int k = 0; k < 4; ++k) {
            const float ox = (k & 1 ? 0.7f : -0.7f) * R, oy = (k & 2 ? 0.7f : -0.7f) * R;
            v += fp_hang_hit(B, p, f3(d.x + ox, d.y + oy, d.z), 1.f, &th, &nh) ? 0.f : 0.25f;
        }
        return v;
    }
    float t, u, c;
    if (shape == 5) {                                            // a tapering shaft
        const float dist = seg_near(p, d, f3(B[0], B[1] - B[4], B[2]), f3(0.f, 2.f * B[4], 0.f), &t, &u);
        c = dist - (B[3] + (B[5] - B[3]) * u);
    } else if (shape >= 1 && shape <= 3) {                       // a round bar (its flat ends eased)
        const int i = shape - 1;
        const float r = B[3 + (i + 1) % 3], hl = fmaxf(B[3 + i] - 0.5f * r, 0.f);
        const float3 ax = f3(i == 0 ? 1.f : 0.f, i == 1 ? 1.f : 0.f, i == 2 ? 1.f : 0.f);
        c = seg_near(p, d, sub3(f3(B[0], B[1], B[2]), mul3(ax, hl)), mul3(ax, 2.f * hl), &t, &u) - r;
    } else if (shape == 4) {                                     // a rounded lump
        const float3 pp = f3((p.x - B[0]) / B[3], (p.y - B[1]) / B[4], (p.z - B[2]) / B[5]);
        const float3 dd = f3(d.x / B[3], d.y / B[4], d.z / B[5]);
        t = fminf(fmaxf(-dot3(pp, dd) / fmaxf(dot3(dd, dd), 1e-12f), 0.f), 1.f);
        const float3 q = add3(pp, mul3(dd, t));
        const float3 Q = f3(q.x * B[3], q.y * B[4], q.z * B[5]);
        c = sqrtf(dot3(Q, Q)) * (1.f - rsqrtf(fmaxf(dot3(q, q), 1e-8f)));
    } else {                                                     // a box
        const float oc[3] = {p.x - B[0], p.y - B[1], p.z - B[2]}, dv[3] = {d.x, d.y, d.z};
        float t0 = 0.f, t1 = 1.f;
        bool miss = false;
        for (int i = 0; i < 3; ++i) {
            if (fabsf(dv[i]) < 1e-9f) { if (fabsf(oc[i]) > B[3 + i]) miss = true; continue; }
            const float inv = 1.f / dv[i];
            float ta = (-B[3 + i] - oc[i]) * inv, tb = (B[3 + i] - oc[i]) * inv;
            if (ta > tb) { const float sw = ta; ta = tb; tb = sw; }
            t0 = fmaxf(t0, ta); t1 = fminf(t1, tb);
        }
        if (!miss && t0 < t1) {                                  // through it: by how deep its middle goes
            t = 0.5f * (t0 + t1);
            c = -fminf(fminf(B[3] - fabsf(oc[0] + t * dv[0]), B[4] - fabsf(oc[1] + t * dv[1])), B[5] - fabsf(oc[2] + t * dv[2]));
        } else {                                                 // past it: the nearest the two come (each to the other, in turn)
            const float idd = 1.f / fmaxf(d.x * d.x + d.y * d.y + d.z * d.z, 1e-12f);
            t = fminf(fmaxf(-(oc[0] * dv[0] + oc[1] * dv[1] + oc[2] * dv[2]) * idd, 0.f), 1.f);
            float qx = 0.f, qy = 0.f, qz = 0.f;
            for (int it = 0; it < 4; ++it) {
                qx = fminf(fmaxf(oc[0] + t * dv[0], -B[3]), B[3]); qy = fminf(fmaxf(oc[1] + t * dv[1], -B[4]), B[4]);
                qz = fminf(fmaxf(oc[2] + t * dv[2], -B[5]), B[5]);
                t = fminf(fmaxf(((qx - oc[0]) * dv[0] + (qy - oc[1]) * dv[1] + (qz - oc[2]) * dv[2]) * idd, 0.f), 1.f);
            }
            const float ex = oc[0] + t * dv[0] - qx, ey = oc[1] + t * dv[1] - qy, ez = oc[2] + t * dv[2] - qz;
            c = sqrtf(ex * ex + ey * ey + ez * ez);
        }
    }
    if (t <= 1e-5f) return 1.f;
    return soft_vis(c, t, R, len);
}
// how far inside an opening (fp_open's) a place on its plane is (< 0: outside it)
__device__ __forceinline__ float fp_open_d(const float x, const float y, const float w, const float h, const float r) {
    float top = h;
    if (r > 1e-4f) { const float Rr = (w * w + r * r) / (2.f * r); top = h - Rr + sqrtf(fmaxf(Rr * Rr - x * x, 0.f)); }
    return fminf(w - fabsf(x), top - y);
}
// fp_shadow for a ball of flame of radius R at L: the same things in the way, each with a soft edge (soft_vis),
// and a slotted plate's slots themselves (their bars' shadows where the flame, seen through them, is narrower than
// a slot; an even light where it is wider).
__device__ float fp_soft(const float* __restrict__ FP, const float3 p, const float3 L, const float R)
{
    const float3 dl = sub3(L, p);
    const float len = sqrtf(dot3(dl, dl));
    float share = 1.f;
    if (FP[FP_W2] < 1e3f) {
        const float z2 = FP[FP_Z2], z1 = FP[FP_Z1];
        if ((p.z - z2) * (L.z - z2) < 0.f) {
            const float s = (z2 - p.z) / dl.z, w = R * s + 0.004f;
            share *= smooth(-w, w, fp_open_d(p.x + s * dl.x, p.y + s * dl.y, FP[FP_W2], FP[FP_H2], FP[FP_R2]));
        }
        if ((p.z - z1) * (L.z - z1) < 0.f) {
            const float s = (z1 - p.z) / dl.z, w = R * s + 0.004f;
            share *= smooth(-w, w, fp_open_d(p.x + s * dl.x, p.y + s * dl.y, FP[FP_W1], FP[FP_H1], FP[FP_R1]));
        }
        if (share < 1e-4f) return 0.f;
    }
    if (FP[FP_FY] < -1e-4f && p.y * L.y < 0.f) {
        const float s = -p.y / dl.y, x = p.x + s * dl.x, z = p.z + s * dl.z;
        if (fabsf(x) < FP[FP_BEDW] && z > FP[FP_BEDZ0] && z < FP[FP_BEDZ1]) {
            const float pch = FP[FP_GRIDP], gap = pch - FP[FP_GRIDW];
            if (pch < 1e-4f) return 0.f;
            const float open = fmaxf(gap - FP[FP_GRIDT] * fabsf(dl.x / dl.y), 0.f) / pch;
            const float q = x / pch, fx = fabsf(q - floorf(q) - 0.5f) * pch;
            const float sharp = fminf(fmaxf(1.f - FP[FP_GLOWS] * fminf(fabsf(p.y), fabsf(L.y)) / (FP[FP_GLOWH] * gap), 0.f), 1.f);
            share *= open * (1.f - sharp) + sharp * (fx < 0.5f * gap && open > 0.f ? 1.f : 0.f);
            if (share < 1e-4f) return 0.f;
        }
    }
    const int nb = (int)FP[(p.z < FP[FP_Z2] && L.z < FP[FP_Z2]) ? FP_NIN : FP_NBOX];
    const float il = 1.f / fmaxf(len * len, 1e-12f);
    float vis = 1.f;
    for (int b = 0; b < nb && vis > 0.003f; ++b) {
        const float* B = FP + FP_BOX + 8 * b;
        const float3 oc = f3(B[0] - p.x, B[1] - p.y, B[2] - p.z);
        const float tq = fminf(fmaxf(dot3(oc, dl) * il, 0.f), 1.f);
        const float3 qv = sub3(oc, mul3(dl, tq));
        const float m = R * tq + 0.004f;
        if (dot3(qv, qv) > 2.f * (B[3] * B[3] + B[4] * B[4] + B[5] * B[5] + m * m)) continue;
        const int sc = (int)B[7];
        if (sc % 10 == 6) {                                      // a slotted plate
            if ((p.z - B[2]) * (L.z - B[2]) < 0.f) {
                const float s = (B[2] - p.z) / dl.z, x = p.x + s * dl.x - B[0], y = p.y + s * dl.y - B[1];
                const float a = R * s + 0.002f;                  // (half of what the flame covers of the plate, from p)
                const float in = smooth(-a, a, B[3] - fabsf(x)) * smooth(-a, a, B[4] - fabsf(y));
                if (in > 0.f) {
                    const float pch = 0.001f * (sc / 1000);
                    const float sl = fmaxf(0.001f * ((sc / 10) % 100) - 2.f * B[5] * fabsf(dl.x / dl.z), 0.f);
                    // (the open width up to x: so many whole slots and the part of the one x is at)
                    const float q1 = (x + a) / pch + 0.5f, n1 = floorf(q1), q0 = (x - a) / pch + 0.5f, n0 = floorf(q0);
                    const float i1 = n1 * sl + fminf(fmaxf((q1 - n1 - 0.5f) * pch, -0.5f * sl), 0.5f * sl);
                    const float i0 = n0 * sl + fminf(fmaxf((q0 - n0 - 0.5f) * pch, -0.5f * sl), 0.5f * sl);
                    const float rim = smooth(-a, a, B[4] - 0.014f - fabsf(y));
                    const float T = rim * (i1 - i0) / (2.f * a) + (1.f - rim) * 0.1f;
                    share *= 1.f - in * (1.f - T);
                }
            }
            continue;
        }
        vis *= fp_piece_soft(B, p, dl, R, len);
    }
    return share * (0.1f + 0.9f * vis);
}
// Which pieces can stand between p and any place within R of C (the fire's lights, all of them): bit b of pm =
// piece b.  A piece is out of it when the ball round it lies clear of the cone from p to that ball of lights (the
// nearest the cone's skin comes to its middle is found, not searched for: the distance less the skin's is convex).
__device__ void fp_between(const float* __restrict__ FP, const float3 p, const float3 C, const float R, unsigned* pm)
{
    pm[0] = 0u; pm[1] = 0u; pm[2] = 0u;
    const float3 pc = sub3(C, p);
    const float pc2 = fmaxf(dot3(pc, pc), 1e-12f), il = 1.f / pc2, k = R * rsqrtf(pc2);
    const int nb = (int)FP[FP_NBOX];
    if (k > 0.98f) {                                             // (p is in among the lights: any of them)
        for (int b = 0; b < nb; ++b) pm[b >> 5] |= 1u << (b & 31);
        return;
    }
    const float kk = k * rsqrtf(1.f - k * k) * rsqrtf(pc2);
    for (int b = 0; b < nb; ++b) {
        const float* B = FP + FP_BOX + 8 * b;
        const float3 oc = f3(B[0] - p.x, B[1] - p.y, B[2] - p.z);
        const float t0 = dot3(oc, pc) * il, h = sqrtf(fmaxf(dot3(oc, oc) - t0 * t0 * pc2, 0.f));
        const float s = fminf(fmaxf(t0 + h * kk, 0.f), 1.f);
        const float3 qv = sub3(oc, mul3(pc, s));
        const float rr = sqrtf(B[3] * B[3] + B[4] * B[4] + B[5] * B[5]) + R * s + 0.01f;
        if (dot3(qv, qv) <= rr * rr) pm[b >> 5] |= 1u << (b & 31);
    }
}
// How near (m) the nearest piece (ironwork, stones, marble: its box) is to p; `far` if none is nearer.
__device__ float fp_near(const float* __restrict__ FP, const float3 p, const float far)
{
    float d2 = far * far;
    for (int b = 0, nb = (int)FP[FP_NBOX]; b < nb; ++b) {
        const float* B = FP + FP_BOX + 8 * b;
        if ((int)B[7] % 10 == 9 || (int)B[7] % 10 == 7) continue;    // (glass, a clip box)
        if ((int)B[7] % 10 == 8) {                               // (the hanging body: its lens's box)
            const float hx = fmaxf(fabsf(p.x - B[0]) - B[3], 0.f), hy = fmaxf(fabsf(p.y - B[1]) - B[4], 0.f), hz = fmaxf(fabsf(p.z - B[2]) - B[3], 0.f);
            d2 = fminf(d2, hx * hx + hy * hy + hz * hz);
            continue;
        }
        const bool shaft = (int)B[7] % 10 == 5;
        if ((int)B[7] % 10 == 4) {                               // (a lump: as far as it is outside it, nearly)
            const float qx = (p.x - B[0]) / B[3], qy = (p.y - B[1]) / B[4], qz = (p.z - B[2]) / B[5], q2 = qx * qx + qy * qy + qz * qz;
            const float mr = fminf(B[3], fminf(B[4], B[5])), lim = 1.f + far / mr;
            if (q2 > lim * lim) continue;
            const float q = fmaxf(sqrtf(q2) - 1.f, 0.f) * mr;
            d2 = fminf(d2, q * q);
            continue;
        }
        const float dx = fmaxf(fabsf(p.x - B[0]) - B[3], 0.f), dy = fmaxf(fabsf(p.y - B[1]) - B[4], 0.f);
        const float dz = fmaxf(fabsf(p.z - B[2]) - (shaft ? B[3] : B[5]), 0.f);
        d2 = fminf(d2, dx * dx + dy * dy + dz * dz);
    }
    return sqrtf(d2);
}
// A cast-iron register grate's front, as it comes out of the mould: how far (m) the casting stands out, e from
// the opening's arris outwards across the band (b1 wide), s along it.  A bead at the arris; a frieze between two
// fillets, paterae and lozenges turn about along it; a row of pearls; an ogee out to the mantel.
__device__ float fp_cast_front(const float e, const float s, const float b1)
{
    float h = 0.f;
    { const float k = (e - 0.008f) / 0.008f;
      h = 0.0065f * sqrtf(fmaxf(1.f - k * k, 0.f)); }
    const float e0 = 0.022f, e1 = b1 - 0.030f, ec = 0.5f * (e0 + e1), hw = 0.5f * (e1 - e0);
    h += 0.0022f * (smooth(0.0035f, 0.0015f, fabsf(e - e0)) + smooth(0.0035f, 0.0015f, fabsf(e - e1)));
    if (e > e0 && e < e1) {
        const float p = 0.0762f, q = s / p, iq = floorf(q + 0.5f), la = (q - iq) * p, lb = e - ec;
        if (((int)iq) & 1) {                                     // a lozenge, sunk in its middle
            const float dd = fabsf(la) / (0.40f * p) + fabsf(lb) / (0.86f * hw);
            h += 0.0030f * smooth(1.f, 0.86f, dd) - 0.0018f * smooth(0.52f, 0.40f, dd);
        } else {                                                 // a patera: a boss, eight petals, cupped
            const float rr = sqrtf(la * la + lb * lb) / (0.90f * hw), th = atan2f(lb, la);
            const float pet = 0.30f + 0.70f * fabsf(cosf(4.f * th));
            h += 0.0045f * sqrtf(fmaxf(1.f - rr * rr / 0.055f, 0.f))
               + (rr < 1.f ? 0.0050f * pet * sinf(3.14159f * fminf(fmaxf((rr - 0.18f) / 0.82f, 0.f), 1.f)) : 0.f);
        }
    }
    { const float ep = b1 - 0.019f, q = s / 0.0127f, fa = (q - floorf(q) - 0.5f) * 0.0127f;
      h += 0.0042f * sqrtf(fmaxf(1.f - (fa * fa + (e - ep) * (e - ep)) / (0.0048f * 0.0048f), 0.f)); }
    h += 0.0035f * (1.f - cosf(3.14159f * smooth(b1 - 0.011f, b1, e)));
    return h;
}
// ... and its plate, over the fire's arch (e from the arch outwards, th round it from the crown, R the arch's
// radius): a bead at the arch, then a fan of flutes
__device__ float fp_cast_plate(const float e, const float th, const float R)
{
    const float k = (e - 0.007f) / 0.007f, s = th * R;
    float h = 0.0055f * sqrtf(fmaxf(1.f - k * k, 0.f));
    const float q = s / 0.021f, fq = 2.f * fabsf(q - floorf(q) - 0.5f);
    h += 0.0040f * sqrtf(fmaxf(1.f - fq * fq, 0.f)) * smooth(0.016f, 0.030f, e) * smooth(0.135f, 0.115f, e);
    h += 0.0025f * smooth(0.0035f, 0.0015f, fabsf(e - 0.142f));
    return h;
}
// Firewood stacked as a piece (material 23, a bar along z): split ends, pale and ringed, a dark band of bark round
// them, cracks out from the heart; along its length, bark in furrows.
__device__ void fp_firewood(const float* __restrict__ B, const float3 P, const float3 n, const float var,
                            const unsigned seed, float3* alb, float* gloss, FpX* fx)
{
    const float r = B[3], rx = P.x - B[0], ry = P.y - B[1], rr = sqrtf(rx * rx + ry * ry) / r;
    const float th = atan2f(ry, rx);
    if (fabsf(n.z) > 0.9f) {                                     // an end
        const float wob = 0.06f * (fbm(rx * 30.f + 9.f * var, ry * 30.f, seed + 801u) - 0.5f);
        const float ring = 0.5f + 0.5f * sinf((rr + wob) * (34.f + 20.f * var));
        const float crack = smooth(0.06f, 0.0f, fabsf(sinf(th * 3.f + 5.f * var + 1.5f * (fbm(rr * 4.f, th, seed + 802u) - 0.5f)))) * smooth(0.15f, 0.5f, rr);
        float3 c = mix3(f3(0.42f, 0.30f, 0.17f), f3(0.33f, 0.22f, 0.12f), 0.45f * ring);
        c = mix3(c, f3(0.22f, 0.14f, 0.075f), smooth(0.55f, 0.f, rr) * 0.35f);              // (heartwood)
        c = mul3(c, (0.85f + 0.3f * fbm(rx * 140.f, ry * 140.f, seed + 803u)) * (1.f - 0.7f * crack));
        c = mul3(c, 0.75f + 0.25f * var);
        *alb = mix3(c, f3(0.06f, 0.045f, 0.035f), smooth(0.86f, 0.93f, rr));               // (the bark's edge)
        fx->rough = 0.95f; fx->cav = 1.f - 0.6f * crack;
    } else {                                                     // the bark
        const float fur = fbm(th * r * 55.f + 7.f * var, P.z * 4.f, seed + 804u), fine = fbm(th * r * 300.f, P.z * 30.f, seed + 805u);
        const float ridge = smooth(0.35f, 0.65f, fur);
        *alb = mul3(f3(0.085f, 0.065f, 0.050f), (0.5f + 0.8f * ridge) * (0.8f + 0.4f * fine) * (0.8f + 0.4f * var));
        fx->rough = 1.f; fx->cav = 0.55f + 0.45f * ridge;
    }
    fx->metal = 0.f; *gloss = 0.f;
}
// What a ray that has missed the logs, the embers and the ironwork comes to: the bed, the hearth, a cheek, the
// plate, the surround's front, the fireback; outdoors, the ground or the night.
__device__ __noinline__ void fp_place(const float3 o, const float3 d, const float* __restrict__ FP, const unsigned seed,
                         const float* __restrict__ LG, const int nl, float3* Po, float3* no, float3* albo,
                         float* code, float* su, float* sv, float* ao, float* d4, float* gloss, FpX* fx)
{
    const float u = d.x, v = d.y;
    const float z0 = FP[FP_Z0], w0 = FP[FP_W0], z1 = FP[FP_Z1], w1 = FP[FP_W1], z2 = FP[FP_Z2], w2 = FP[FP_W2];
    const float fy = FP[FP_FY];
    const bool built = w2 < 1e3f;
    float t = 1e9f, sgn = 1.f, slope = 0.f, za = 0.f;
    int what = -1;                    // 0 fireback, 1 2 a cheek (behind, before the plate), 3 plate, 4 front, 5 hearth, 6 bed
    if (v < 0.f) {
        const float tb = -o.y / v, bx = o.x + u * tb, bz = o.z - tb;
        if (fy > -1e-4f || (fabsf(bx) < FP[FP_BEDW] && bz > FP[FP_BEDZ0] && bz < FP[FP_BEDZ1])
            || bx * bx + bz * bz < FP[FP_BEDR] * FP[FP_BEDR]) { t = tb; what = 6; }
        else { t = (fy - o.y) / v; what = 5; }
    }
    bool in = true;                   // the ray is still on its way in
    if (built) {
        #pragma unroll
        for (int st = 0; st < 2 && in; ++st) {                   // the front, then the plate
            const float zs = st == 0 ? z2 : z1, ws = st == 0 ? w2 : w1, zb = st == 0 ? z1 : z0, wb = st == 0 ? w1 : w0;
            const float ts = o.z - zs;
            if (ts >= t) { in = false; break; }
            if (!fp_open(o.x + u * ts, o.y + v * ts, ws, FP[st == 0 ? FP_H2 : FP_H1], FP[st == 0 ? FP_R2 : FP_R1])) {
                t = ts; what = 4 - st; in = false; break;
            }
            if (zs - zb > 1e-4f) {                               // the cheeks behind it
                const float s = (ws - wb) / (zs - zb), c = wb + s * (o.z - zb);
                const float tr = fabsf(u + s) > 1e-9f ? (c - o.x) / (u + s) : -1.f;
                const float tl = fabsf(s - u) > 1e-9f ? (c + o.x) / (s - u) : -1.f;
                if (tr > 0.f && tr < t && o.z - tr >= zb && o.z - tr <= zs) { t = tr; what = 2 - st; sgn = 1.f; slope = s; za = zb; in = false; }
                if (tl > 0.f && tl < t && o.z - tl >= zb && o.z - tl <= zs) { t = tl; what = 2 - st; sgn = -1.f; slope = s; za = zb; in = false; }
            }
        }
    }
    if (in && FP[FP_HASBACK] > 0.5f) {
        float tb = o.z - z0;
        if (FP[FP_VBK] > 0.f) {                                  // a room's corner behind it, at x = VX: the wall to
            const float kl = FP[FP_VBK], kr = FP[FP_VKR], xc = FP[FP_VX];   // its left z0 + kl (xc - x), to its right z0 + kr (x - xc)
            const float tr = (o.z - z0 - kr * (o.x - xc)) / (1.f + kr * u), tl = (o.z - z0 - kl * (xc - o.x)) / (1.f - kl * u);
            tb = 1e9f;
            if (tr > 0.f && o.x + u * tr >= xc) tb = tr;
            if (tl > 0.f && o.x + u * tl < xc && tl < tb) tb = tl;
        }
        if (tb < t) { t = tb; what = 0; }
    }
    float3 P = add3(o, mul3(d, fminf(t, 60.f))), n = f3(0.f, 0.f, 1.f), alb = f3(0.f, 0.f, 0.f);
    float gl = 0.f;
    fx->rough = 1.f; fx->metal = 0.f; fx->cav = 1.f;
    *code = 0.f; *su = 0.f; *sv = 0.f; *ao = 1.f; d4[0] = 0.f; d4[1] = 0.f; d4[2] = 0.f; d4[3] = 0.f;
    if (what >= 5) {
        P.y = what == 6 ? 0.f : fy;
        n = f3(0.f, 1.f, 0.f);
        const bool outside = built && P.z > z2;
        float3 fa;
        fx->px = P.x; fx->py = P.y; fx->pz = P.z;
        if (what == 6 && fy < -1e-4f) fa = f3(0.f, 0.f, 0.f);
        else fp_matl((int)FP[outside ? FP_MHEARTH : FP_MFLOOR], P.x, P.z, f3(1.f, 0.f, 0.f), f3(0.f, 0.f, 1.f), 0.5f, FP, seed, &fa, &n, &gl, fx);
        if (what == 6) {                                         // the bed: ash, lumps of ember (as the plain hearth's)
            const float ex = P.x / FP[FP_FOOTX], ez = (P.z + 0.01f) / FP[FP_FOOTZ];
            const float foot = 1.f - smooth(0.55f, 1.05f, sqrtf(ex * ex + ez * ez) + 0.25f * (fbm(P.x * 14.f, P.z * 14.f, seed + 90u) - 0.5f));
            float f1, f2, id, ox, oy;
            const float wx = P.x + 0.014f * (fbm(P.x * 30.f, P.z * 30.f, seed + 96u) - 0.5f);
            const float wz = P.z + 0.014f * (fbm(P.x * 30.f + 9.f, P.z * 30.f, seed + 97u) - 0.5f);
            voro(wx * 41.f, wz * 41.f * 1.35f, seed + 91u, &f1, &f2, &id, &ox, &oy);
            const float lump = smooth(0.02f, 0.16f, f2 - f1) * foot;
            const float m1 = fbm(P.x * 17.f, P.z * 17.f, seed + 92u), m2 = fbm(P.x * 95.f, P.z * 95.f, seed + 93u);
            const float3 ash = mul3(f3(0.30f, 0.285f, 0.265f), (0.35f + 0.8f * m1) * (0.6f + 0.6f * m2));
            const float ashy = fy < -1e-4f ? 1.f : 1.f - smooth(0.9f, 2.1f, sqrtf(ex * ex + ez * ez) + 0.6f * (m1 - 0.5f));
            alb = mix3(fa, ash, ashy);
            const float gap = fminf(fmaxf(pile_sdf(LG, nl, add3(P, f3(0.f, 0.03f, 0.f)), -1) / 0.06f, 0.f), 1.f);
            const float blot = smooth(0.38f, 0.62f, fbm(P.x * 150.f, P.z * 150.f, seed + 98u));
            *code = -1.f; *su = P.x; *sv = P.z; *ao = 0.3f + 0.7f * gap;
            d4[0] = (id > 0.42f ? 1.f : 0.f) * smooth(0.f, 0.05f, f2 - f1) * (0.25f + 0.75f * blot) * (0.5f + 0.5f * smooth(0.3f, 0.02f, f2 - f1));
            d4[1] = id; d4[2] = smooth(0.02f, 0.16f, f2 - f1); d4[3] = 0.15f + 0.85f * blot * smooth(0.35f, 0.03f, f2 - f1);
            n = norm3(f3(n.x * (1.f - ashy) - 1.6f * ox * lump, 1.f, n.z * (1.f - ashy) - 1.6f * oy * lump));
            gl *= 1.f - ashy;
            alb = mul3(alb, *ao);
        } else {                                                 // the hearth under and round a grate: ash has sifted down
            const float dx = fmaxf(fabsf(P.x) - FP[FP_BEDW], 0.f), dz = fmaxf(P.z - FP[FP_BEDZ1], 0.f);
            const float m1 = fbm(P.x * 17.f, P.z * 17.f, seed + 92u), m2 = fbm(P.x * 95.f, P.z * 95.f, seed + 93u);
            const float dust = smooth(0.16f, 0.f, sqrtf(dx * dx + dz * dz) + 0.08f * (m1 - 0.5f)) * (0.45f + 0.55f * m2);
            alb = mix3(fa, mul3(f3(0.30f, 0.285f, 0.265f), 0.5f + 0.6f * m1), 0.85f * dust);
            gl *= 1.f - dust; fx->rough += (1.f - fx->rough) * dust;
        }
        // where the hearth meets the walls it is darker (and, inside, sooty)
        if (built) {
            const float wz = P.z > z1 ? w1 + (w2 - w1) * (P.z - z1) / fmaxf(z2 - z1, 1e-4f) : w0 + (w1 - w0) * (P.z - z0) / fmaxf(z1 - z0, 1e-4f);
            const float dw = outside ? P.z - z2 + fmaxf(w2 - fabsf(P.x), 0.f) : fminf(wz - fabsf(P.x), P.z - z0);
            alb = mul3(alb, 0.6f + 0.4f * smooth(0.f, 0.10f, dw));
            fx->cav *= 0.6f + 0.4f * smooth(0.f, 0.10f, dw);
        }
    } else if (what >= 0) {
        float a = P.x, shade = 1.f, soot = 0.f;
        const float b = P.y - fy, sr = FP[FP_SOOTR];
        float3 ta = f3(1.f, 0.f, 0.f);
        int mat = (int)FP[FP_MBACK];
        const int carved = (int)FP[FP_CARVED];                   // 1 a carved chimneypiece, 2 a cast register grate
        const float smudge = 0.4f * (fbm(P.x * 5.f + P.z * 3.f, P.y * 5.f, seed + 103u) - 0.5f);
        // (soot hangs in runs where the smoke has licked up the wall)
        const float runs = 0.25f * (fbm(P.x * 26.f + P.z * 26.f, P.y * 2.2f, seed + 104u) - 0.5f);
        if (what == 0) {
            const float sx = P.x / (0.5f * sr), sy = (P.y - 0.05f) / (0.75f * sr);
            soot = smooth(1.15f, 0.25f, sqrtf(sx * sx + sy * sy) + smudge + runs);
            if (built) shade = 0.5f + 0.5f * smooth(0.f, 0.09f, w0 - fabsf(P.x));          // (the corner with a cheek: shut in)
            if (FP[FP_VBK] > 0.f) {                              // a room's corner: each wall its own
                const float sd = P.x >= FP[FP_VX] ? 1.f : -1.f, k = sd > 0.f ? FP[FP_VKR] : FP[FP_VBK], kn = rsqrtf(1.f + k * k);
                const float al = fabsf(P.x - FP[FP_VX]) / kn;    // (along the wall from the corner)
                n = f3(-sd * k * kn, 0.f, kn);
                ta = f3(sd * kn, 0.f, k * kn);
                a = al + (sd < 0.f ? 37.f : 0.f);
                shade = 0.45f + 0.55f * smooth(0.f, 0.45f, al);  // (the corner itself: shut in)
                if (sd > 0.f) mat = (int)FP[FP_MBACKR];
            }
        } else if (what <= 2) {
            const float k = rsqrtf(1.f + slope * slope);
            n = f3(-sgn * k, 0.f, slope * k);
            ta = f3(sgn * slope * k, 0.f, k);
            a = (P.z - za) / k + 3.1f * sgn + (what == 2 ? 7.7f : 0.f);
            mat = (int)FP[what == 1 ? FP_MCHA : FP_MCHB];
            if (mat == 4) a = (P.z - za) / k + 0.1524f * (20.f * sgn + 40.f);   // (tiles: whole ones from the cheek's back edge)
            const float sx = (P.z - z0) / (0.6f * sr), sy = (P.y - 0.05f) / (0.9f * sr);
            if (what == 1) soot = smooth(1.15f, 0.25f, 0.2f + sqrtf(sx * sx + sy * sy) + smudge + runs);
            if (what == 1) shade = 0.5f + 0.5f * smooth(0.f, 0.09f, (P.z - za) / k);           // (the corner with the back)
        } else if (what == 3) {                                  // the plate
            mat = (int)FP[FP_MPLATE];
            const float r1 = FP[FP_R1], h1 = FP[FP_H1];
            if (carved == 2 && r1 > 1e-4f) {                     // a register's: cast in relief round its arch
                const float R = (w1 * w1 + r1 * r1) / (2.f * r1), cy = h1 - R, ey = 0.0012f;
                const float rr = sqrtf(P.x * P.x + (P.y - cy) * (P.y - cy));
                const bool over = P.y > h1 - r1;
                const float e = over ? fmaxf(rr - R, fabsf(P.x) - w1) : fabsf(P.x) - w1;
                const float th = over ? atan2f(P.x, P.y - cy) : (P.y - cy) / R;
                const float c0 = fp_cast_plate(e, th, R);
                const float de = (fp_cast_plate(e + ey, th, R) - c0) / ey, ds = (fp_cast_plate(e, th + ey / R, R) - c0) / ey;
                const float3 ve = over ? f3(P.x / fmaxf(rr, 1e-4f), (P.y - cy) / fmaxf(rr, 1e-4f), 0.f) : f3(P.x > 0.f ? 1.f : -1.f, 0.f, 0.f);
                const float3 vs = over ? f3(ve.y, -ve.x, 0.f) : f3(0.f, 1.f, 0.f);
                n = norm3(sub3(n, add3(mul3(ve, de), mul3(vs, ds))));
                if (e < 0.014f) P.z = z1 - 0.006f;               // (the arris looks in at the fire)
            } else {                                             // a plain one: a bead round its opening
                const float e = fmaxf(fabsf(P.x) - w1, P.y - h1);
                shade = 1.f - 0.5f * smooth(0.012f, 0.f, fabsf(e - 0.02f));
            }
        } else {                                                 // the front: slips, then the jambs, then the wall
            const float e = fmaxf(fabsf(P.x) - w2, P.y - FP[FP_H2]), b1 = FP[FP_BAND1], b2 = b1 + FP[FP_BAND2];
            const bool side = fabsf(P.x) - w2 > P.y - FP[FP_H2];
            mat = (int)FP[e < b1 ? FP_MFRONT : (e < b2 ? FP_MSURR : FP_MWALL)];
            if (e >= b1 && e < b2) a += 13.7f;                   // (the jambs are other pieces of stone than the slips)
            shade = (1.f - 0.6f * smooth(0.006f, 0.f, fabsf(e - b1))) * (1.f - 0.6f * smooth(0.008f, 0.f, fabsf(e - b2)))
                  * (1.f - 0.35f * smooth(0.02f, 0.f, e));
            if (carved == 1) {
                // (a carved chimneypiece: its slips are moulded, a bead at the arris, the ground standing 7 mm proud
                // of them with an ogee; the shape is in the way the face turns, not drawn on)
                shade = 1.f;
                if (e < b1 + 0.004f) {
                    const float k0 = (e - 0.009f) / 0.007f, k1 = (e + 0.0012f - 0.009f) / 0.007f;
                    const float h0 = 0.005f * sqrtf(fmaxf(1.f - k0 * k0, 0.f)) + 0.0035f * (1.f - cosf(3.14159f * smooth(b1 - 0.014f, b1, e)));
                    const float h1 = 0.005f * sqrtf(fmaxf(1.f - k1 * k1, 0.f)) + 0.0035f * (1.f - cosf(3.14159f * smooth(b1 - 0.014f, b1, e + 0.0012f)));
                    const float dh = (h1 - h0) / 0.0012f;
                    if (side) n = norm3(f3(-(P.x > 0.f ? dh : -dh), 0.f, 1.f));
                    else n = norm3(f3(0.f, -dh, 1.f));
                    if (e < 0.012f) P.z = z2 - 0.006f;           // (the arris looks in at the fire)
                }
            } else if (carved == 2) {                            // a cast register: its front is the casting
                shade = 1.f - 0.5f * smooth(0.010f, 0.f, e - b1) * (e > b1 ? 1.f : 0.f);
                if (e < b1) {
                    const float s = side ? P.y - fy : P.x, ey = 0.0012f;
                    const float c0 = fp_cast_front(e, s, b1);
                    const float de = (fp_cast_front(e + ey, s, b1) - c0) / ey, ds = (fp_cast_front(e, s + ey, b1) - c0) / ey;
                    const float3 ve = side ? f3(P.x > 0.f ? 1.f : -1.f, 0.f, 0.f) : f3(0.f, 1.f, 0.f);
                    const float3 vs = side ? f3(0.f, 1.f, 0.f) : f3(1.f, 0.f, 0.f);
                    n = norm3(sub3(n, add3(mul3(ve, de), mul3(vs, ds))));
                    shade = 0.6f + 0.4f * smooth(0.f, 0.004f, c0);          // (the ground between what stands out: shut in)
                    if (e < 0.016f) P.z = z2 - 0.006f;           // (the arris looks in at the fire)
                }
            }
        }
        fx->px = P.x; fx->py = P.y; fx->pz = P.z;
        fp_matl(mat, a, b, ta, f3(0.f, 1.f, 0.f), 0.5f, FP, seed, &alb, &n, &gl, fx);
        soot *= FP[FP_SOOT];
        // (soot is black, but a wall under it is still a wall: it lies thickest in the joints and the hollows and
        // never quite hides a face, so the courses show wherever the fire's light reaches)
        alb = mix3(alb, mul3(f3(0.036f, 0.033f, 0.031f), 0.7f + 0.6f * smudge + 0.3f), fminf(soot * (0.72f + 0.6f * (1.f - fx->cav)), 0.95f));
        alb = mul3(alb, shade * (0.55f + 0.45f * smooth(0.f, 0.12f, b)));
        gl *= 1.f - soot; fx->rough += (1.f - fx->rough) * soot;
        fx->cav *= shade * (0.55f + 0.45f * smooth(0.f, 0.12f, b));
    }
    if (what >= 0 && what <= 5) {                                // what stands on or against it shuts it in there
        const float kn = 0.5f + 0.5f * smooth(0.f, 0.07f, fp_near(FP, P, 0.08f));
        alb = mul3(alb, kn); fx->cav *= kn;
    } else if (what == 6 && FP[FP_FY] > -1e-4f) {                // ... and the ground under a stone, a fire-dog's foot
        alb = mul3(alb, 0.3f + 0.7f * smooth(0.f, 0.045f, fp_near(FP, P, 0.05f)));
    }
    *Po = P; *no = n; *albo = alb; *gloss = gl;
}
// ------------------------------------------------------------------ the fireplace (style): end

// CP: cam x y z, tan half height, aspect, shift, seed.  LT: 15 light points (3 places x 4, then 3 in the embers).
// code: 0 the fireback, -1 the hearth floor (su, sv = where on the bed), j + 1 a log's side, j + 1.5 its end
// (su, sv = where on its fuel map).  d4: for wood {crack, block id, where ash settles (an end: its charred
// rim), hot spot}; for the floor {where an ember shows, lump id, lump, hot spot}.
struct Surf { float3 alb; float z; float G4[8]; float code, su, sv, ao; float d4[4]; float3 nn; float gl, rg, jf, zz; float e3[3]; };
// What a surface is to the light that falls on it live (lf_comp), in 8 bytes: which way it faces (octahedral, 12 bits
// each way), its roughness, its polish (F0), how much of the light its joint lets in, its depth.
__device__ __forceinline__ uint2 pk6(const float3 n, const float rough, const float gl, const float jf, const float z) {
    const float il = 1.f / fmaxf(fabsf(n.x) + fabsf(n.y) + fabsf(n.z), 1e-9f);
    float a = n.x * il, b = n.y * il;
    if (n.z < 0.f) { const float a0 = a; a = (1.f - fabsf(b)) * (a0 >= 0.f ? 1.f : -1.f); b = (1.f - fabsf(a0)) * (b >= 0.f ? 1.f : -1.f); }
    const unsigned ia = (unsigned)(fminf(fmaxf(0.5f * a + 0.5f, 0.f), 1.f) * 4095.f + 0.5f), ib = (unsigned)(fminf(fmaxf(0.5f * b + 0.5f, 0.f), 1.f) * 4095.f + 0.5f);
    const unsigned r = (unsigned)(fminf(fmaxf(rough, 0.f), 1.f) * 255.f + 0.5f), g = (unsigned)(sqrtf(fminf(fmaxf(gl, 0.f), 1.f)) * 255.f + 0.5f);
    const unsigned j = (unsigned)(fminf(fmaxf(jf, 0.f), 1.f) * 255.f + 0.5f), zi = (unsigned)(fminf(fmaxf((z + 6.f) * (1.f / 12.f), 0.f), 1.f) * 65535.f + 0.5f);
    return make_uint2(ia | (ib << 12) | (r << 24), zi | (g << 16) | (j << 24));
}
__device__ __forceinline__ float3 un6n(const uint2 v) {
    const float a = (v.x & 4095u) * (2.f / 4095.f) - 1.f, b = ((v.x >> 12) & 4095u) * (2.f / 4095.f) - 1.f;
    float3 n = make_float3(a, b, 1.f - fabsf(a) - fabsf(b));
    if (n.z < 0.f) { n.x = (1.f - fabsf(b)) * (a >= 0.f ? 1.f : -1.f); n.y = (1.f - fabsf(a)) * (b >= 0.f ? 1.f : -1.f); }
    const float il = rsqrtf(n.x * n.x + n.y * n.y + n.z * n.z);
    return make_float3(n.x * il, n.y * il, n.z * il);
}
__device__ __forceinline__ float un6z(const uint2 v) { return (v.y & 65535u) * (12.f / 65535.f) - 6.f; }
//@fp copy begin
__device__ __noinline__ void pile_sample(const float u, const float v, const float* __restrict__ LG, const int nl,
                            const float* __restrict__ CP, const float* __restrict__ LT,
                            const float4* __restrict__ FA, const float* __restrict__ CO, const int nco, Surf* out,
                            const float* __restrict__ LS)
{
    const float3 o = f3(CP[0], CP[1], CP[2]);
    const unsigned seed = (unsigned)CP[6];
    const float3 d = f3(u, v, -1.f);

    Hit best; best.t = 1e9f; best.tilt = f3(0.f, 0.f, 0.f); int who = -1;
    float jfs = 1.f, glh = 0.f, rgh = 0.94f;                     // (a scanned face's relief: what of the fire's light it lets in; its polish)
    float jD = 0.f, j1 = 0.f, j2 = 0.f;                          // a joint the place is in (FpX): the lights shade it
    float3 jax = f3(0.f, 0.f, 0.f), jnz = f3(0.f, 0.f, 1.f);
    for (int j = 0; j < nl; ++j) {                              // each log's outline wavers on its own
        if (LG[8 * j + 7] <= 0.f) continue;
        const float wx = (fbm(u * 34.f + 13.1f * j, v * 34.f, seed + 3u * j) - 0.5f) * 0.0042f
                       + (vnoise(u * 210.f, v * 210.f + 7.7f * j, seed + 5u) - 0.5f) * 0.0011f;
        const float wy = (fbm(u * 34.f, v * 34.f + 9.3f * j, seed + 3u * j + 1u) - 0.5f) * 0.0042f
                       + (vnoise(u * 210.f + 3.3f * j, v * 210.f, seed + 6u) - 0.5f) * 0.0011f;
        Hit h;
        // (the log as it has burnt, not the cylinder it began as)
        if (log_hit_prof(LG + 8 * j, FA, j, LS + 8 * j, o, f3(u + wx, v + wy, -1.f), &h, best.t)) { best = h; who = j; }
    }
    // the bed's lumps: CO = {x, y, z, size, 1 / its stretch across, 1 / its stretch up, 0, 0} each, a little
    // flattened, their outlines wavering together
    int coal = -1;
    float3 cn = f3(0.f, 1.f, 0.f);
    {
        const float sq = 0.78f;
        const float cwx = (fbm(u * 60.f + 3.f, v * 60.f, seed + 110u) - 0.5f) * 0.0034f;
        const float cwy = (fbm(u * 60.f, v * 60.f + 7.f, seed + 111u) - 0.5f) * 0.0034f;
        // (only a ray that passes through the heap's box looks for them)
        const float du = u + cwx, dv = v + cwy;
        const float tx0 = (-0.46f - o.x) / du, tx1 = (0.46f - o.x) / du, ty0 = (-0.03f - o.y) / dv, ty1 = (0.15f - o.y) / dv;
        const float tn = fmaxf(fmaxf(fminf(tx0, tx1), fminf(ty0, ty1)), o.z - 0.34f);
        const float tf = fminf(fminf(fmaxf(tx0, tx1), fmaxf(ty0, ty1)), o.z + 0.34f);
        const int nc = (tn < tf && tf > 0.f && tn < best.t) ? nco : 0;
        for (int c = 0; c < nc; ++c) {                              // (each its own shape: longer, flatter)
            const float* Cc = CO + 8 * c;
            const float ix = Cc[4], iy = Cc[5] / sq;
            const float3 dd = f3(du * ix, dv * iy, -1.f);
            const float a = dot3(dd, dd);
            const float3 oc = f3((o.x - Cc[0]) * ix, (o.y - Cc[1]) * iy, o.z - Cc[2]);
            const float b = dot3(oc, dd), cc = dot3(oc, oc) - Cc[3] * Cc[3];
            const float disc = b * b - a * cc;
            if (disc <= 0.f) continue;
            const float sqd = sqrtf(disc);
            float t = (-b - sqd) / a, tx = (-b + sqd) / a;
            if (t >= best.t || tx <= 1e-4f) continue;
            // a lump of char is a broken thing: flat faces where it came away from the log, four to a lump
            float3 fm = f3(0.f, 0.f, 0.f); bool flat = false;
            for (int k = 0; k < 4; ++k) {
                const float hz = 2.f * hash1((unsigned)c, (unsigned)k, seed + 130u) - 1.f;
                const float ha = 6.2831853f * hash1((unsigned)c, (unsigned)k, seed + 131u);
                const float hr = sqrtf(fmaxf(1.f - hz * hz, 0.f));
                const float3 pm = f3(hr * cosf(ha), hz, hr * sinf(ha));
                const float hk = (0.58f + 0.34f * hash1((unsigned)c, (unsigned)k, seed + 132u)) * Cc[3];
                const float den = dot3(pm, dd), num = hk - dot3(pm, oc);
                if (den < -1e-9f) { const float tk = num / den; if (tk > t) { t = tk; fm = pm; flat = true; } }
                else if (den > 1e-9f) tx = fminf(tx, num / den);
                else if (num < 0.f) tx = -1e9f;
            }
            if (t >= tx) continue;
            if (t > 1e-4f && t < best.t) {
                best.t = t; who = -1; coal = c;
                cn = flat ? norm3(f3(fm.x * ix, fm.y * iy, fm.z))
                          : norm3(f3((oc.x + t * dd.x) * ix, (oc.y + t * dd.y) * iy, oc.z + t * dd.z));
            }
        }
    }
    float3 P, n, alb;
    float code = 0.f, su = 0.f, sv = 0.f, ao = 1.f, d4[4] = {0.f, 0.f, 0.f, 0.f};
    HbJ hj; hj.ax = -1; hj.s = 0.f; hj.lip = 0.f; hj.dep = 0.f;      // (the brick hearth's joint, if in one: hb_brick)
    int hbw = 0;                                                    // (1 its fireback, 2 its floor)
    //@fp pieces
    if (coal >= 0) {
        const float* Cc = CO + 8 * coal;
        P = add3(o, mul3(d, best.t)); n = cn;
        const float hid = hash1((unsigned)coal, seed + 120u);
        // Its face has no pattern on it (owner, 21 Dec: "coals also look fake", of lumps each wrapped in a net of
        // bright lines): char is matt, rough and pitted, and ash dusts it where it looks up.  Its glow is not the
        // face's own: see below (the bed's light), by how shut in the spot is.
        float ca = P.x, cb = P.y;                                   // (across whichever way the face looks: no streaks)
        if (fabsf(cn.y) >= fabsf(cn.x) && fabsf(cn.y) >= fabsf(cn.z)) cb = P.z;
        else if (fabsf(cn.x) > fabsf(cn.z)) ca = P.z;
        const float blot = fbm(ca * 75.f + 5.f * hid, cb * 75.f, seed + 122u);
        const float grit = fbm(ca * 300.f + 9.f * hid, cb * 300.f, seed + 123u);
        const float gap = fminf(fmaxf(pile_sdf(LG, nl, add3(P, mul3(n, 0.03f)), -1) / 0.05f, 0.f), 1.f);
        ao = (0.4f + 0.6f * gap) * (0.6f + 0.4f * smooth(-0.7f, 0.3f, n.y));
        const float dust = smooth(0.1f, 0.9f, n.y) * smooth(0.30f, 0.62f, 0.6f * blot + 0.4f * grit + 0.25f * (hid - 0.5f));
        alb = mul3(mix3(f3(0.030f, 0.027f, 0.025f), f3(0.13f, 0.125f, 0.12f), 0.75f * dust), (0.4f + 1.2f * grit) * ao);
        code = -1.f; su = Cc[0]; sv = Cc[2];
        d4[0] = 0.5f + 2.2f * (grit - 0.5f) + 0.8f * (blot - 0.5f); d4[1] = 0.39f + 0.6f * hid; d4[2] = 2.f; d4[3] = hid;
        {                                                           // rough, not smooth
            const float3 t1 = norm3(f3(-n.z, 0.f, n.x + 1e-4f)), t2 = cross3(n, t1);
            const float gx = fbm(ca * 190.f + 3.f, cb * 190.f, seed + 124u) - 0.5f;
            const float gy = fbm(ca * 190.f, cb * 190.f + 7.f, seed + 125u) - 0.5f;
            n = norm3(add3(n, add3(mul3(t1, 1.1f * gx), mul3(t2, 1.1f * gy))));
        }
    } else if (who >= 0) {
        const float* G = LG + 8 * who;
        const float3 w = f3(G[3], G[4], G[5]);
        const float r = LS[8 * who];                               // (its first radius: the bark does not slide as it thins)
        P = add3(o, mul3(d, best.t));
        n = best.n;
        float3 fr, sd; log_frame(G, &fr, &sd);
        const float3 rel0 = sub3(P, add3(f3(G[0], G[1], G[2]), mul3(w, best.s)));
        su = best.cap ? (best.s > 0.f ? 1.f : 0.f) : best.s / G[6];
        sv = (best.cap ? atan2f(dot3(rel0, sd), dot3(rel0, fr)) : atan2f(dot3(n, sd), dot3(n, fr))) * (1.f / 6.2831853f) + 0.5f;
        code = who + (best.cap ? 1.5f : 1.f);
        const float bn = smooth(0.004f, 0.07f, fsamp(FA, who, su, sv).z);      // how charred it is now: its shape
        if (!best.cap) {
            const float phi = atan2f(dot3(n, sd), dot3(n, fr));
            // Char breaks into blocks along the grain (owner, 21 Dec: an even net of cracks, one cell size all over,
            // "this 'giraffe skin' pattern is particularly unconvincing").  Rows that run with the grain and wander
            // with it; each broken across at its own uneven lengths, so the breaks are staggered like brickwork; the
            // long fissures between rows open for a few blocks' length and shut again, nearly half the cross breaks are
            // not there.  crack = how deep into a fissure this spot is (0 a block's face, 1 its bottom).
            const float cs = best.s + 0.37f * who, cph = cosf(phi), sph = sinf(phi);
            const float wv = fbm(cs * 7.f + 1.3f * cph, 1.3f * sph + 3.f * who, seed + 61u) - 0.5f;
            const float wm = fbm(cs * 21.f + 3.f * cph, 3.f * sph + 5.f * who, seed + 70u) - 0.5f;
            const float jg = fbm(cs * 60.f + 9.f * cph, 9.f * sph + who, seed + 62u) - 0.5f;
            // (rows by the centimetre, not by the turn: a thick log has more of them, not wider; no two the same width)
            const float v0 = phi * r * (1.f / 0.023f) + 1.6f * wv + 0.8f * wm + 0.24f * jg;
            const float vv = v0 + 0.25f * sinf(2.0944f * v0 + 6.2831853f * hash1((unsigned)who, seed + 60u));
            const float ivf = floorf(vv), fv = vv - ivf;
            const float rw = 0.023f * (1.f / (1.f + 0.52f * cosf(2.0944f * v0 + 6.2831853f * hash1((unsigned)who, seed + 60u))));   // this row's width, m
            const int iv = (int)ivf, iv1 = iv + 1;
            const float hv = hash1((unsigned)iv, (unsigned)who, seed + 63u);
            const float len = 0.026f + 0.034f * hv;                // this row's blocks, m ...
            const float ub = cs / len + 7.f * hv;                  // ... each its own length
            const float uu = ub + 0.55f * (vnoise(ub * 0.63f + 13.f * hv, 5.f * hv, seed + 64u) - 0.5f) + 0.16f * jg + 0.5f * wm * (2.f * fv - 1.f);   // (the breaks across lean, each its own way)
            const float iuf = floorf(uu), fu = uu - iuf;
            const unsigned iu = (unsigned)(int)iuf, rk = (unsigned)(iv + 31 * who);
            const float o0 = smooth(0.42f, 0.6f, vnoise(cs * 11.f + 17.3f * iv, 3.1f * iv + who, seed + 65u));
            const float o1 = smooth(0.42f, 0.6f, vnoise(cs * 11.f + 17.3f * iv1, 3.1f * iv1 + who, seed + 65u));
            const float w0 = 0.0080f * o0 * (0.5f + 0.5f * hash1((unsigned)iv, (unsigned)who, seed + 66u));
            const float w1 = 0.0080f * o1 * (0.5f + 0.5f * hash1((unsigned)iv1, (unsigned)who, seed + 66u));
            const float k0 = hash1(iu, rk, seed + 67u), k1 = hash1(iu + 1u, rk, seed + 67u);
            const float x0 = k0 < 0.45f ? 0.f : 0.0064f * (0.4f + 0.6f * k0), x1 = k1 < 0.45f ? 0.f : 0.0064f * (0.4f + 0.6f * k1);
            const float dv0 = fv * rw, dv1 = (1.f - fv) * rw, du0 = fu * len, du1 = (1.f - fu) * len;
            const float cv0 = fmaxf(1.f - dv0 / (w0 + 1e-5f), 0.f), cv1 = fmaxf(1.f - dv1 / (w1 + 1e-5f), 0.f);
            const float cu0 = fmaxf(1.f - du0 / (x0 + 1e-5f), 0.f), cu1 = fmaxf(1.f - du1 / (x1 + 1e-5f), 0.f);
            // (as wide as a fissure gets in deep char: lf_comp opens it from a hair as the char deepens)
            const float crack = fmaxf(fmaxf(cv0, cv1), 0.8f * fmaxf(cu0, cu1));    // (the breaks across are the shallower)
            const float grain = fbm(cs * 30.f, phi * r * 420.f + 5.f * who, seed + 69u);      // char keeps the wood's fibre
            const float id = fminf(fmaxf(0.7f * hash1(iu, rk, seed + 68u) + 0.6f * (grain - 0.5f) + 0.15f, 0.f), 1.f);
            const float bk = fbm(best.s * 22.f, phi * r * 190.f + who, seed + 70u);
            const float ridge = 1.f - fabsf(2.f * fbm(best.s * 9.f, phi * r * 260.f, seed + 71u) - 1.f);
            const float3 bark = mul3(f3(0.105f, 0.072f, 0.048f), 0.35f + 0.9f * bk * (0.4f + 0.6f * ridge));
            alb = bark;                                            // (the char, the ash and the glow: lf_comp, live)
            d4[0] = crack; d4[1] = id;
            d4[2] = smooth(0.42f, 0.74f, fbm(best.s * 38.f + 7.f, phi * r * 38.f, seed + 72u)) * (0.4f + 0.6f * smooth(-0.2f, 0.7f, n.y))
                  * (1.f - 0.85f * smooth(0.15f, 0.6f, crack));
            d4[3] = smooth(0.4f, 0.74f, fbm(best.s * 11.f + 3.1f * who, phi * r * 11.f, seed + 73u));
            const float3 ts = w, tp = cross3(w, n);                // char blocks bulge; bark is rough
            const float bump = smooth(0.25f, 0.6f, bn);            // a block's face bulges, and falls into the fissures round it
            const float bu = 2.f * fu - 1.f, bv = 2.f * fv - 1.f;
            n = norm3(add3(n, add3(mul3(ts, bump * (0.4f * bu * fabsf(bu) + 0.9f * (cu1 * cu1 - cu0 * cu0))),
                                   mul3(tp, bump * (0.4f * bv * fabsf(bv) + 0.9f * (cv1 * cv1 - cv0 * cv0))))));
            n = norm3(add3(n, mul3(tp, (1.f - bn) * 0.5f * (ridge - 0.5f))));
        } else {                                                   // end grain
            const float3 rel = sub3(P, add3(f3(G[0], G[1], G[2]), mul3(w, best.s)));
            const float3 e1 = norm3(cross3(w, f3(0.f, 1.f, 0.f))), e2 = cross3(e1, w);
            const float a = dot3(rel, e1) / r, b = dot3(rel, e2) / r;
            const float ring = 0.5f + 0.5f * sinf(best.rho * r * 1700.f + 5.f * fbm(a * 3.f, b * 3.f, seed + 80u + who));
            const float ray_ = smooth(0.78f, 0.98f, fabsf(sinf(atan2f(b, a) * 3.f + 4.f * fbm(a * 2.f, b * 2.f, seed + 81u))));
            const float3 wood = mul3(f3(0.34f, 0.235f, 0.13f), (0.72f + 0.28f * ring) * (1.f - 0.6f * ray_ * smooth(0.15f, 0.5f, best.rho)));
// end grain checks from the heart outwards as it dries and chars: a few radial splits, each its own length
            const int NR = 6 + (int)(3.f * hash1((unsigned)who, best.s > 0.f ? 1u : 0u, seed + 82u));
            const float av = (atan2f(b, a) * (1.f / 6.2831853f) + 0.5f) * NR + 0.55f * (fbm(a * 2.2f + 3.f * who, b * 2.2f, seed + 83u) - 0.5f);
            const float iaf = floorf(av), fa = av - iaf;
            const int i0 = (((int)iaf % NR) + NR) % NR, i1 = (i0 + 1) % NR;
            const float h0 = hash1((unsigned)i0, (unsigned)who, seed + 84u), h1 = hash1((unsigned)i1, (unsigned)who, seed + 84u);
            const float arc = 6.2831853f / NR * best.rho * r;      // m between two checks, here
            const float c0 = 0.0034f * (0.35f + 0.65f * h0) * smooth(0.6f * h1, 0.6f * h1 + 0.4f, best.rho);
            const float c1 = 0.0034f * (0.35f + 0.65f * h1) * smooth(0.6f * h0, 0.6f * h0 + 0.4f, best.rho);
            const float crack = fmaxf(fmaxf(1.f - fa * arc / (c0 + 1e-5f), 1.f - (1.f - fa) * arc / (c1 + 1e-5f)), 0.f);
            const float id = hash1((unsigned)i0, (unsigned)(who + 17 * (int)(best.rho * 2.3f + h0)), seed + 85u);
            alb = wood;
            d4[0] = crack; d4[1] = id; d4[2] = smooth(0.86f, 0.97f, best.rho) * 0.8f;
            d4[3] = 0.25f + 0.5f * fbm(a * 2.f + who, b * 2.f, seed + 86u);
        }
        n = norm3(add3(n, best.tilt));                             // the slope of the surface as it has burnt
        const float a1 = fminf(fmaxf(fminf(pile_sdf(LG, nl, add3(P, mul3(n, 0.016f)), who), P.y + 0.016f * n.y) / 0.016f, 0.f), 1.f);
        const float a2 = fminf(fmaxf(fminf(pile_sdf(LG, nl, add3(P, mul3(n, 0.05f)), who), P.y + 0.05f * n.y) / 0.05f, 0.f), 1.f);
        ao = (0.35f + 0.65f * a1) * (0.5f + 0.5f * a2);
        alb = mul3(alb, ao);
    } else {
        //@fp place
        const float tf = v < 0.f ? -o.y / v : 1e9f, tw = o.z - ZWALL;
        if (tf < tw) {                                             // the hearth: ash, lumps of ember, soot
            P = add3(o, mul3(d, tf)); P.y = 0.f;
            const float ex = P.x / 0.32f, ez = (P.z + 0.01f) / 0.19f;
            const float foot = 1.f - smooth(0.55f, 1.05f, sqrtf(ex * ex + ez * ez) + 0.25f * (fbm(P.x * 14.f, P.z * 14.f, seed + 90u) - 0.5f));
            float f1, f2, id, ox, oy;
            const float wx = P.x + 0.014f * (fbm(P.x * 30.f, P.z * 30.f, seed + 96u) - 0.5f);
            const float wz = P.z + 0.014f * (fbm(P.x * 30.f + 9.f, P.z * 30.f, seed + 97u) - 0.5f);
            voro(wx * 41.f, wz * 41.f * 1.35f, seed + 91u, &f1, &f2, &id, &ox, &oy);
            const float lump = smooth(0.02f, 0.16f, f2 - f1) * foot;
            const float m1 = fbm(P.x * 17.f, P.z * 17.f, seed + 92u), m2 = fbm(P.x * 95.f, P.z * 95.f, seed + 93u);
            const float3 ash = mul3(f3(0.30f, 0.285f, 0.265f), (0.35f + 0.8f * m1) * (0.6f + 0.6f * m2));
            const float m0 = vnoise(P.x * 6.f, P.z * 6.f, seed + 94u);
            const float ashy = 1.f - smooth(0.9f, 2.1f, sqrtf(ex * ex + ez * ez) + 0.6f * (m1 - 0.5f));
            float3 stone = f3(0.f, 0.f, 0.f), pn = f3(0.f, 1.f, 0.f);
            float drift = 0.f;
            FpX fxp;
            if (ashy < 0.995f) {                                   // (where the ash is not all there is to see)
                float glp; fxp.px = P.x; fxp.py = P.y; fxp.pz = P.z;
                fp_matl(27, P.x + 0.31f, P.z + 0.02f, f3(1.f, 0.f, 0.f), f3(0.f, 0.f, 1.f), 0.5f, CP + FP_AT, seed, &stone, &pn, &glp, &fxp);
                // (a hearth is swept, not scrubbed: dulled grey, sooty towards the wall; ash lies on in the joints and in drifts)
                stone = mul3(mix3(stone, f3(0.125f, 0.115f, 0.105f), 0.35f), (0.7f + 0.5f * m0) * (0.55f + 0.45f * smooth(0.f, 0.14f, P.z - ZWALL)));
                drift = 0.7f * smooth(0.50f, 0.74f, 0.55f * m1 + 0.45f * m0 + 0.5f * (1.f - fxp.cav));
            }
            const float ashk = fmaxf(ashy, drift);
            if (ashy < 0.995f) jfs = 1.f + (fxp.jf - 1.f) * (1.f - ashk);
            if (ashy < 0.995f) { jD = fxp.jD * (1.f - ashk); j1 = fxp.j1; j2 = fxp.j2; jax = f3(fxp.jx, fxp.jy, fxp.jz); jnz = f3(0.f, 1.f, 0.f); }
            alb = mix3(stone, ash, ashk);                          // (the char lumps and their glow: lf_comp, live)
            const float gap = fminf(fmaxf(pile_sdf(LG, nl, add3(P, f3(0.f, 0.03f, 0.f)), -1) / 0.06f, 0.f), 1.f);
            const float blot = smooth(0.38f, 0.62f, fbm(P.x * 150.f, P.z * 150.f, seed + 98u));
            code = -1.f; su = P.x; sv = P.z; ao = 0.3f + 0.7f * gap;
            d4[0] = (id > 0.42f ? 1.f : 0.f) * smooth(0.f, 0.05f, f2 - f1) * (0.25f + 0.75f * blot) * (0.5f + 0.5f * smooth(0.3f, 0.02f, f2 - f1));
            d4[1] = id; d4[2] = smooth(0.02f, 0.16f, f2 - f1); d4[3] = 0.15f + 0.85f * blot * smooth(0.35f, 0.03f, f2 - f1);
            n = norm3(f3(pn.x * (1.f - ashk) - 1.6f * ox * lump, 1.f, pn.z * (1.f - ashk) - 1.6f * oy * lump));
            alb = mul3(alb, ao);
        } else {                                                   // the fireback: sooty brick
            P = add3(o, mul3(d, tw));
            const float* FPh = CP + FP_AT;
            float glb; FpX fxb; fxb.px = P.x; fxb.py = P.y; fxb.pz = P.z;
            n = f3(0.f, 0.f, 1.f);
            fp_matl(26, P.x, P.y, f3(1.f, 0.f, 0.f), f3(0.f, 1.f, 0.f), 0.5f, FPh, seed, &alb, &n, &glb, &fxb);
            jfs = fxb.jf; glh = glb; rgh = fxb.rough;
            jD = fxb.jD; j1 = fxb.j1; j2 = fxb.j2; jax = f3(fxb.jx, fxb.jy, fxb.jz);
            // Soot and ash (owner, 23 Dec: "they just look utterly cgi").  In photographs of fireboxes lit by their own
            // fire what the eye reads first on the brick is the soot: not a smooth fan but clouds with ragged, feathered
            // edges, run in streaks up the wall, thick over the fire and thinner to the sides, over brick and joint
            // alike.  Low down behind the flames it is burnt off: the brick there is clean and baked paler, its edge
            // ragged too.  Ash dusts the lowest courses in drifts.  Thin soot browns the brick, thick soot
            // blackens it; a pit holds more, a broken face is sooted as the rest (years of fires since).
            const float wx = P.x + 0.09f * (fbm(P.x * 3.3f, P.y * 3.3f, seed + 130u) - 0.5f);
            const float wy = P.y + 0.09f * (fbm(P.x * 3.3f + 5.f, P.y * 3.3f + 2.f, seed + 131u) - 0.5f);
            const float n1 = fbm(wx * 5.f, wy * 5.f, seed + 103u), n2 = fbm(wx * 24.f, wy * 2.4f, seed + 104u);
            const float n3 = fbm(wx * 15.f, wy * 12.f, seed + 132u), n4 = fbm(P.x * 62.f, P.y * 50.f, seed + 133u);
            const float xx = (P.x - 0.02f + 0.16f * (n1 - 0.5f)) / (0.26f + 0.36f * fmaxf(P.y, 0.f));
            const float fan = expf(-0.5f * xx * xx) * smooth(-0.02f, 0.30f, P.y + 0.14f * (n1 - 0.5f));
            const float wash = smooth(0.30f, 0.03f, P.y + 0.14f * (n1 - 0.5f) + 0.07f * (n3 - 0.5f))
                             * smooth(0.36f, 0.12f, fabsf(P.x - 0.02f) + 0.09f * (n3 - 0.5f));
            const float n0 = fbm(wx * 1.6f, wy * 1.3f, seed + 135u);                 // (and over the whole wall, by the metre)
            // (fbm keeps near its middle: its terms are weighted up so that the clouds have edges at the sides too)
            const float dens = (0.14f + 0.85f * fan + 1.30f * (n0 - 0.5f) + 1.50f * (n1 - 0.5f) + 0.35f * (n2 - 0.5f)
                                + 0.80f * (n3 - 0.5f) + 0.30f * (n4 - 0.5f) + 0.25f * (1.f - fxb.cav)) * (1.f - 0.1f * fxb.raw) - 0.9f * wash;
            const float thin = smooth(-0.04f, 0.50f, dens), thick = smooth(0.55f, 0.95f, dens), bt = 1.f - 0.50f * thin;
            alb = f3(alb.x * bt * (1.f - 0.06f * thin), alb.y * bt, alb.z * bt * (1.f + 0.04f * thin));      // (thin: browned)
            alb = mix3(alb, mul3(f3(0.030f, 0.027f, 0.026f), 0.75f + 0.5f * n4), 0.80f * thick);         // (thick: black)
            alb = mul3(alb, 1.f + 0.25f * wash);                 // (burnt clean, baked paler)
            {                                                      // ash: a dusting on the lowest courses, in drifts
                const float dust = smooth(0.22f, 0.02f, P.y + 0.10f * (n1 - 0.5f)) * smooth(0.42f, 0.66f, 0.6f * n3 + 0.4f * n4);
                alb = mix3(alb, mul3(f3(0.27f, 0.25f, 0.23f), 0.7f + 0.5f * n4), 0.55f * dust);
            }
            alb = mul3(alb, 0.55f + 0.45f * smooth(0.0f, 0.12f, P.y));
            // (the room's own dim light on it, as on any place's walls: the fireplaces' room hook)
            const float3 Lr = norm3(f3(-0.45f, 0.6f, 0.62f));
            d4[2] = FPh[FP_FILL] * fxb.cav * fmaxf((dot3(n, Lr) + 0.3f) / 1.3f, 0.f) * (0.55f + 0.45f * smooth(0.0f, 0.12f, P.y));
        }
        //@fp place end
    }
    if (code < -0.5f) {
        // The bed's own light (owner, 21 Dec, with photographs of hot coals: the light comes from between and under
        // the lumps, yellow-white deep in the gaps, orange, then dull red on their flanks; a face that looks into
        // the open is dark, matt, ash on it).  So a spot glows by how shut in it is: by the lumps beside it (near,
        // and looked at), the bed under it, a log lying over it.  d4 = {how much it glows, the lump's own heat's
        // turn, 2 a lump / the floor's crumbs, how hot (0 dull red .. 1 yellow-white)}; lf_comp has the bed's heat.
        const float rr = coal >= 0 ? CO[8 * coal + 3] : 0.014f;
        const float3 q0 = add3(P, mul3(coal >= 0 ? cn : f3(0.f, 1.f, 0.f), 0.3f * rr));
        float open = 1.f;
        if (fabsf(P.x) < 0.5f && fabsf(P.z + 0.01f) < 0.38f && P.y < 0.2f) {
            for (int k = 0; k < nco; ++k) {
                if (k == coal) continue;
                const float* Ck = CO + 8 * k;
                const float qx = (q0.x - Ck[0]) * Ck[4], qy = (q0.y - Ck[1]) * Ck[5] * (1.f / 0.78f), qz = q0.z - Ck[2];
                const float q2 = (qx * qx + qy * qy + qz * qz) / (Ck[3] * Ck[3]);
                if (q2 < 2.6f) open *= smooth(0.93f, 1.6f, sqrtf(q2));
            }
            open *= 0.45f + 0.55f * fminf(fmaxf(pile_sdf(LG, nl, q0, -1) / 0.045f, 0.f), 1.f);
        }
        if (coal >= 0) {
            const float under = 0.7f * (1.f - smooth(0.f, 0.8f * rr, q0.y));            // the bed under it
            // (a hot lump's flanks are a dull red of their own; only a face that looks up into the open is dark)
            const float flank = 0.42f * smooth(0.8f, -0.1f, cn.y);
            const float shut = fminf(fmaxf(1.f - open * (1.f - under), flank) * (0.3f + 0.9f * d4[3]), 1.f);     // (each lump its own heat)
            const float mott = fminf(fmaxf(d4[0], 0.f), 1.f);
            // (char is pitted: its glow is grained with dark, till deep in a gap all of it is alight)
            d4[0] = smooth(0.04f, 0.6f, shut) * (0.25f + 0.75f * fmaxf(mott, smooth(0.6f, 1.f, shut)));
            d4[3] = shut;
        } else {
            const float shut = 1.f - open;
            const float bl = fbm(P.x * 150.f, P.z * 150.f, seed + 98u);
            const float crumb = smooth(0.5f, 0.72f, fbm(P.x * 46.f + 2.f, P.z * 62.f, seed + 99u)) * (0.3f + 0.7f * smooth(0.38f, 0.62f, bl));
            d4[0] = fminf(fmaxf(0.5f * crumb, smooth(0.08f, 0.7f, shut) * (0.45f + 0.75f * bl)), 1.f);
            d4[3] = fmaxf(shut * (0.5f + 0.45f * bl), 0.3f * crumb);
        }
    }
    // The fire's light: NCH places in the flames (G4[0..6]: LT has their middles; after the embers' three, their
    // radius as casters of shadow, its square as givers of light, and their level), then the ember bed (G4[7]).
    // A place is a ball of flame, not a point: its light falls off as 1 / (r2 + its radius^2), with no flat top
    // near it (a log's face beside a flame has a gradient, and it shifts as the places' shares do); within it the
    // light comes from all round (the cosine eases to a half); and its shadow of a log has a soft edge (log_soft).
    float e3[3] = {0.f, 0.f, 0.f};
    float G4[8] = {0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f};
    float jq0 = 1e-9f, jq1 = 1e-9f, glo = glh, rgo = rgh;
    const float zt = P.z;
    const float3 Ps = add3(P, mul3(n, 0.004f));
    const float Rsh = LT[3 * (NCH + 3)], Rl2 = LT[3 * (NCH + 3) + 1], Lk = LT[3 * (NCH + 3) + 2];
    for (int k = 0; k < NCH + 3; ++k) {
        const float3 Lp = f3(LT[3 * k], LT[3 * k + 1], LT[3 * k + 2]);
        const float3 dl = sub3(Lp, Ps);
        const float r2 = dot3(dl, dl);
        const float cs = dot3(n, dl) * rsqrtf(r2 + 1e-9f);
        const float cw = fmaxf((cs + 0.2f) / 1.2f, 0.f), in = k < NCH ? Rl2 / (r2 + Rl2) : 0.f;
        float e = (cw * (1.f - in * in) + 0.5f * in * in) * 0.0625f / (r2 + (k < NCH ? Rl2 : 0.0045f));
        if (jD > 0.f) {                                            // down in a joint: the arris between it and this light
            const float lt = dot3(dl, jax), ln = dot3(dl, jnz);
            const float jk = 0.14f + 0.86f * smooth(-0.0008f, 0.0012f, (ln * (lt > 0.f ? j1 : j2) - jD * fabsf(lt)) * rsqrtf(r2 + 1e-9f));
            if (k < NCH) { jq0 += e; jq1 += e * jk; }
            e *= jk;
        }
        if (e > 1e-4f && k < NCH && Rsh > 0.f) {                   // (Rsh < 0: the flames' shadows are worked out live, lf_lv1)
            const float len = sqrtf(r2);
            float v = 1.f;
            for (int j = 0; j < nl && v > 0.003f; ++j) if (LG[8 * j + 7] > 0.f) v *= log_soft(LG + 8 * j, Ps, dl, Rsh, len);
            e *= 0.12f + 0.88f * v;
        }
        e = fminf(e, k < NCH ? 4.f : 1.6f);
        //@fp light
        if (k < NCH) G4[k] += e; else { G4[7] += e * (1.f / 3.f); e3[k - NCH] = e * (1.f / 3.f); }
    }
    //@fp room
    for (int k = 0; k < NCH; ++k) G4[k] *= jfs;
    for (int k = 0; k < 3; ++k) out->e3[k] = e3[k];
    out->nn = n; out->gl = glo; out->rg = rgo; out->jf = jfs * jq1 / jq0; out->zz = zt;
    out->alb = alb; out->z = P.z; out->code = code; out->su = su; out->sv = sv; out->ao = ao;
    out->d4[0] = d4[0]; out->d4[1] = d4[1]; out->d4[2] = d4[2]; out->d4[3] = d4[3];
    // (the level: of the flames' light on what is built round the fire, which is what the rooms were tuned by)
    for (int k = 0; k < 8; ++k) out->G4[k] = (k < NCH && code == 0.f) ? Lk * G4[k] : G4[k];
}
// four samples a pixel: g0 = albedo as it would be unburnt, and how much of the pixel is the surface g3 names;
// g1 = light from the three places and the embers; g2 = the samples' depths (which slices show in front of the surface);
// g3 = which surface (Surf.code), where on its fuel map, its shading by what is near; g4 = Surf.d4.
// Traced a band of rows at a time (Y0 on): the logs burn down and settle, and the picture is re-traced behind.
extern "C" __global__
void lf_gbuf(h4* __restrict__ g0, h4* __restrict__ g1, h4* __restrict__ g2, const int W, const int H,
             const float* __restrict__ LG, const int nl, const float* __restrict__ CP, const float* __restrict__ LT,
             h4* __restrict__ g3, h4* __restrict__ g4, const float4* __restrict__ FA, const int Y0,
             const float* __restrict__ CO, const int nco, const int ns, const int X0,
             const float* __restrict__ LS, h4* __restrict__ g5, uint2* __restrict__ g6)
{
    const int x = X0 + blockIdx.x * blockDim.x + threadIdx.x, y = Y0 + blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float sx[4] = {0.375f, 0.875f, 0.125f, 0.625f}, sy[4] = {0.125f, 0.375f, 0.625f, 0.875f};
    float4 a = make_float4(0.f, 0.f, 0.f, 0.f), b = a, b2 = a;  // (b: three places and the embers; b2: four more places)
    Surf s[4];
    const float inv = 1.f / ns;                                   // (ns = 1: a quick trace, while something falls)
    for (int k = 0; k < ns; ++k) {
        const float px = ns == 1 ? 0.5f : sx[k], py = ns == 1 ? 0.5f : sy[k];
        const float u = ((x + px) / W * 2.f - 1.f) * CP[3] * CP[4], v = (1.f - (y + py) / H * 2.f) * CP[3] + CP[5];
        pile_sample(u, v, LG, nl, CP, LT, FA, CO, nco, &s[k], LS);
        a.x += s[k].alb.x; a.y += s[k].alb.y; a.z += s[k].alb.z;
        b.x += s[k].G4[0]; b.y += s[k].G4[1]; b.z += s[k].G4[2]; b.w += s[k].G4[7];
        b2.x += s[k].G4[3]; b2.y += s[k].G4[4]; b2.z += s[k].G4[5]; b2.w += s[k].G4[6];
    }
    int bk = 0, bc = 0;                                           // the surface most of the pixel is
    for (int k = 0; k < ns; ++k) {
        int c = 0;
        for (int m = 0; m < ns; ++m) c += (floorf(s[m].code) == floorf(s[k].code)) ? 1 : 0;
        if (c > bc) { bc = c; bk = k; }
    }
    if (s[bk].code < 0.5f && ns > 1) {
        // Two built surfaces in one pixel (a rim against the wall behind it): it is lit as the nearer kind its samples
        // agree on, so each sample's colour goes in by the light that one has against that surface's.
        int cb = 0;
        for (int k = 0; k < ns; ++k) if (floorf(s[k].code) == floorf(s[bk].code)) {
            int c = 0;
            for (int m = 0; m < ns; ++m) c += floorf(s[m].code) == floorf(s[k].code) && fabsf(s[m].zz - s[k].zz) < 0.04f ? 1 : 0;
            if (c > cb) { cb = c; bk = k; }
        }
        if (cb < bc) {
            float lb = 0.004f;
            for (int c = 0; c < 8; ++c) lb += s[bk].G4[c];
            a = make_float4(0.f, 0.f, 0.f, 0.f);
            for (int k = 0; k < ns; ++k) {
                float lk = 0.004f;
                for (int c = 0; c < 8; ++c) lk += s[k].G4[c];
                const float q = floorf(s[k].code) == floorf(s[bk].code) ? fminf(lk / lb, 3.f) : 1.f;
                a.x += q * s[k].alb.x; a.y += q * s[k].alb.y; a.z += q * s[k].alb.z;
            }
        }
    }
    const int keep = (int)CP[7];                                  // (a box round moving logs: bit j = log j moves)
    if (keep) {
        // Only they are drawn again: a pixel one of them is in now, or was (g3 names what a pixel shows), or an
        // edge (part of one of them may be in it).  The rest keeps the last whole trace's light, in the box as
        // outside it: drawn again here it had this moment's shadows, and the box showed (22 Dec).
        const int wi = (int)floorf(ld4(g3[y * W + x]).x) - 1;
        bool m = (wi >= 0 && ((keep >> wi) & 1)) || ld4(g0[y * W + x]).w < 0.999f;
        for (int k = 0; k < ns; ++k) { const int ci = (int)floorf(s[k].code) - 1; m = m || (ci >= 0 && ((keep >> ci) & 1)); }
        if (!m) return;
    }
    if (s[bk].code == 0.f && ns > 1) {                            // what is built: its polish and the room's light on
        float wq = 0.f, qx = 0.f, qy = 0.f, q1 = 0.f, q2 = 0.f, q3 = 0.f;     // it are the pixel's, not one sample's
        int nc = 0;
        for (int k = 0; k < ns; ++k) if (s[k].code == 0.f) {
            const float wk = s[k].d4[0];
            wq += wk; qx += wk * s[k].su; qy += wk * s[k].sv; q1 += wk * s[k].d4[1]; q3 += wk * s[k].d4[3]; q2 += s[k].d4[2]; ++nc;
        }
        if (wq > 1e-6f) { s[bk].su = qx / wq; s[bk].sv = qy / wq; s[bk].d4[1] = q1 / wq; s[bk].d4[3] = q3 / wq; }
        s[bk].d4[0] = wq / nc; s[bk].d4[2] = q2 / nc;
    }
    g0[y * W + x] = pk4(make_float4(inv * a.x, inv * a.y, inv * a.z, inv * bc));
    if (s[bk].code < 0.5f) {
        // (what is built and the floor are lit live: of the places' light they keep three sums, the flames' left, middle
        // and right, which the meter goes by, and in the other four the embers' three)
        b.x += b2.x; b.y += b2.y + b2.w; b.z += b2.z; b2 = make_float4(0.f, 0.f, 0.f, 0.f);
        for (int k = 0; k < ns; ++k) { b2.x += s[k].e3[0]; b2.y += s[k].e3[1]; b2.z += s[k].e3[2]; }
    }
    g1[y * W + x] = pk4(make_float4(inv * b.x, inv * b.y, inv * b.z, inv * b.w));
    g5[y * W + x] = pk4(make_float4(inv * b2.x, inv * b2.y, inv * b2.z, inv * b2.w));
    g2[y * W + x] = pk4(make_float4(s[0].z, s[1 % ns].z, s[2 % ns].z, s[3 % ns].z));    // (lf_comp: slice_vis)
    g3[y * W + x] = pk4(make_float4(s[bk].code, s[bk].su, s[bk].sv, s[bk].ao));
    g4[y * W + x] = pk4(make_float4(s[bk].d4[0], s[bk].d4[1], s[bk].d4[2], s[bk].d4[3]));
    {   // (how it faces: the mean of the samples of that surface; where they disagree it is that much rougher)
        float3 m = make_float3(0.f, 0.f, 0.f); float mr = 0.f, mg = 0.f, mj = 0.f, nm = 0.f;
        for (int k = 0; k < ns; ++k) if (floorf(s[k].code) == floorf(s[bk].code) && (s[bk].code >= 0.5f || fabsf(s[k].zz - s[bk].zz) < 0.04f)) {
            m.x += s[k].nn.x; m.y += s[k].nn.y; m.z += s[k].nn.z; mr += s[k].rg; mg += s[k].gl; mj += s[k].jf; nm += 1.f;
        }
        const float im = 1.f / nm, len = sqrtf(m.x * m.x + m.y * m.y + m.z * m.z) * im;
        const float ro = mr * im, r4 = ro * ro * ro * ro + 0.5f * fmaxf(1.f - len, 0.f);
        g6[y * W + x] = pk6(m, sqrtf(sqrtf(fminf(r4, 1.f))), mg * im, mj * im, s[bk].zz);
    }
}
extern "C" __global__
void lf_gbuf_r(h4* __restrict__ g0, h4* __restrict__ g1, h4* __restrict__ g2, const int W, const int H,
             const float* __restrict__ LG, const int nl, const float* __restrict__ CP, const float* __restrict__ LT,
             h4* __restrict__ g3, h4* __restrict__ g4, const float4* __restrict__ FA, const int Y0,
             const float* __restrict__ CO, const int nco, const int ns, const int X0,
             const float* __restrict__ LS, h4* __restrict__ g5, uint2* __restrict__ g6)
{
    // One thread a sample: the launch is twice the pixels each way (16 x 4 pixels to a block of 32 x 8 threads),
    // each thread traces one of its pixel's samples into shared memory, and then the pixel's first thread does the
    // sums, the vote and the writes exactly as when it traced them itself one after another.  (On the P4000 a
    // band's time is its blocks', each as long as its slowest pixel: four samples in a row before, one now.)
    const int tx = blockIdx.x * blockDim.x + threadIdx.x, ty = blockIdx.y * blockDim.y + threadIdx.y;
    const int x = X0 + (tx >> 1), y = Y0 + (ty >> 1), kt = ((ty & 1) << 1) | (tx & 1);
    const bool in = x < W && y < H;
    __shared__ Surf sh[256];
    const int pi = (((int)threadIdx.y >> 1) * 16 + ((int)threadIdx.x >> 1)) * 4;
    const float sx[4] = {0.375f, 0.875f, 0.125f, 0.625f}, sy[4] = {0.125f, 0.375f, 0.625f, 0.875f};
    if (in && kt < ns) {
        const float px = ns == 1 ? 0.5f : sx[kt], py = ns == 1 ? 0.5f : sy[kt];
        const float u = ((x + px) / W * 2.f - 1.f) * CP[3] * CP[4], v = (1.f - (y + py) / H * 2.f) * CP[3] + CP[5];
        pile_sample(u, v, LG, nl, CP, LT, FA, CO, nco, &sh[pi + kt], LS);
    }
    __syncthreads();
    if (!in || kt != 0) return;
    float4 a = make_float4(0.f, 0.f, 0.f, 0.f), b = a, b2 = a;  // (b: three places and the embers; b2: four more places)
    Surf s[4];
    const float inv = 1.f / ns;                                   // (ns = 1: a quick trace, while something falls)
    for (int k = 0; k < ns; ++k) {
        s[k] = sh[pi + k];
        a.x += s[k].alb.x; a.y += s[k].alb.y; a.z += s[k].alb.z;
        b.x += s[k].G4[0]; b.y += s[k].G4[1]; b.z += s[k].G4[2]; b.w += s[k].G4[7];
        b2.x += s[k].G4[3]; b2.y += s[k].G4[4]; b2.z += s[k].G4[5]; b2.w += s[k].G4[6];
    }
    int bk = 0, bc = 0;                                           // the surface most of the pixel is
    for (int k = 0; k < ns; ++k) {
        int c = 0;
        for (int m = 0; m < ns; ++m) c += (floorf(s[m].code) == floorf(s[k].code)) ? 1 : 0;
        if (c > bc) { bc = c; bk = k; }
    }
    if (s[bk].code < 0.5f && ns > 1) {
        // Two built surfaces in one pixel (a rim against the wall behind it): it is lit as the nearer kind its samples
        // agree on, so each sample's colour goes in by the light that one has against that surface's.
        int cb = 0;
        for (int k = 0; k < ns; ++k) if (floorf(s[k].code) == floorf(s[bk].code)) {
            int c = 0;
            for (int m = 0; m < ns; ++m) c += floorf(s[m].code) == floorf(s[k].code) && fabsf(s[m].zz - s[k].zz) < 0.04f ? 1 : 0;
            if (c > cb) { cb = c; bk = k; }
        }
        if (cb < bc) {
            float lb = 0.004f;
            for (int c = 0; c < 8; ++c) lb += s[bk].G4[c];
            a = make_float4(0.f, 0.f, 0.f, 0.f);
            for (int k = 0; k < ns; ++k) {
                float lk = 0.004f;
                for (int c = 0; c < 8; ++c) lk += s[k].G4[c];
                const float q = floorf(s[k].code) == floorf(s[bk].code) ? fminf(lk / lb, 3.f) : 1.f;
                a.x += q * s[k].alb.x; a.y += q * s[k].alb.y; a.z += q * s[k].alb.z;
            }
        }
    }
    const int keep = (int)CP[7];                                  // (a box round moving logs: bit j = log j moves)
    if (keep) {
        // Only they are drawn again: a pixel one of them is in now, or was (g3 names what a pixel shows), or an
        // edge (part of one of them may be in it).  The rest keeps the last whole trace's light, in the box as
        // outside it: drawn again here it had this moment's shadows, and the box showed (22 Dec).
        const int wi = (int)floorf(ld4(g3[y * W + x]).x) - 1;
        bool m = (wi >= 0 && ((keep >> wi) & 1)) || ld4(g0[y * W + x]).w < 0.999f;
        for (int k = 0; k < ns; ++k) { const int ci = (int)floorf(s[k].code) - 1; m = m || (ci >= 0 && ((keep >> ci) & 1)); }
        if (!m) return;
    }
    if (s[bk].code == 0.f && ns > 1) {                            // what is built: its polish and the room's light on
        float wq = 0.f, qx = 0.f, qy = 0.f, q1 = 0.f, q2 = 0.f, q3 = 0.f;     // it are the pixel's, not one sample's
        int nc = 0;
        for (int k = 0; k < ns; ++k) if (s[k].code == 0.f) {
            const float wk = s[k].d4[0];
            wq += wk; qx += wk * s[k].su; qy += wk * s[k].sv; q1 += wk * s[k].d4[1]; q3 += wk * s[k].d4[3]; q2 += s[k].d4[2]; ++nc;
        }
        if (wq > 1e-6f) { s[bk].su = qx / wq; s[bk].sv = qy / wq; s[bk].d4[1] = q1 / wq; s[bk].d4[3] = q3 / wq; }
        s[bk].d4[0] = wq / nc; s[bk].d4[2] = q2 / nc;
    }
    g0[y * W + x] = pk4(make_float4(inv * a.x, inv * a.y, inv * a.z, inv * bc));
    if (s[bk].code < 0.5f) {
        // (what is built and the floor are lit live: of the places' light they keep three sums, the flames' left, middle
        // and right, which the meter goes by, and in the other four the embers' three)
        b.x += b2.x; b.y += b2.y + b2.w; b.z += b2.z; b2 = make_float4(0.f, 0.f, 0.f, 0.f);
        for (int k = 0; k < ns; ++k) { b2.x += s[k].e3[0]; b2.y += s[k].e3[1]; b2.z += s[k].e3[2]; }
    }
    g1[y * W + x] = pk4(make_float4(inv * b.x, inv * b.y, inv * b.z, inv * b.w));
    g5[y * W + x] = pk4(make_float4(inv * b2.x, inv * b2.y, inv * b2.z, inv * b2.w));
    g2[y * W + x] = pk4(make_float4(s[0].z, s[1 % ns].z, s[2 % ns].z, s[3 % ns].z));    // (lf_comp: slice_vis)
    g3[y * W + x] = pk4(make_float4(s[bk].code, s[bk].su, s[bk].sv, s[bk].ao));
    g4[y * W + x] = pk4(make_float4(s[bk].d4[0], s[bk].d4[1], s[bk].d4[2], s[bk].d4[3]));
    {   // (how it faces: the mean of the samples of that surface; where they disagree it is that much rougher)
        float3 m = make_float3(0.f, 0.f, 0.f); float mr = 0.f, mg = 0.f, mj = 0.f, nm = 0.f;
        for (int k = 0; k < ns; ++k) if (floorf(s[k].code) == floorf(s[bk].code) && (s[bk].code >= 0.5f || fabsf(s[k].zz - s[bk].zz) < 0.04f)) {
            m.x += s[k].nn.x; m.y += s[k].nn.y; m.z += s[k].nn.z; mr += s[k].rg; mg += s[k].gl; mj += s[k].jf; nm += 1.f;
        }
        const float im = 1.f / nm, len = sqrtf(m.x * m.x + m.y * m.y + m.z * m.z) * im;
        const float ro = mr * im, r4 = ro * ro * ro * ro + 0.5f * fmaxf(1.f - len, 0.f);
        g6[y * W + x] = pk6(m, sqrtf(sqrtf(fminf(r4, 1.f))), mg * im, mj * im, s[bk].zz);
    }
}
// The detail layer (_detail_begin): what is built round the fire and the hearth floor, without the logs and the
// bed's lumps, as one number a pixel: Q = its albedo's brightness x the light on it (the flames' places' in equal
// shares, the embers', the room's), to the power the screen's code takes light to (1 / 2.4).  mode 0: Q at the
// picture's own size (W x H = w x h, four samples as the picture's pre-pass has), into qi.  mode 1: at the
// output's size, and what is kept is the gain that takes the picture's Q, scaled up as the picture is (bilinear,
// the edge repeated), to this one: a byte, 128 + 96 log2 of it.  A band of rows at a time (Y0 on), or a tile of
// one (X0 on).
extern "C" __global__
void lf_gbuf_q(float* __restrict__ qi, unsigned char* __restrict__ det, const int W, const int H, const int w, const int h,
               const float* __restrict__ LG, const float* __restrict__ CP, const float* __restrict__ LT,
               const float4* __restrict__ FA, const float* __restrict__ CO, const float* __restrict__ LS,
               const int Y0, const int ns, const int mode, const float q0, const float ca, const int X0)
{
    // A thread a sample, as lf_gbuf_r (blocks of 32 x 8 threads; the launch is the pixels x the samples each way:
    // 2 x 2 for four, 2 x 1 for two): each traces its own into shared memory, the pixel's first does the sums.
    const int sxn = ns > 1 ? 2 : 1, syn = ns > 2 ? 2 : 1;
    const int qx = blockIdx.x * blockDim.x + threadIdx.x, qy = blockIdx.y * blockDim.y + threadIdx.y;
    const int x = X0 + qx / sxn, y = Y0 + qy / syn, kt = (qy % syn) * sxn + qx % sxn;
    const bool in = x < W && y < H;
    __shared__ float sal[256], slt[256];
    const int me = (int)threadIdx.y * 32 + (int)threadIdx.x;
    const float sx[4] = {0.375f, 0.875f, 0.125f, 0.625f}, sy[4] = {0.125f, 0.375f, 0.625f, 0.875f};
    if (in) {
        Surf s;
        const int kk = ns == 2 ? 3 * kt : kt;                     // (two: the pair that lies across the pixel)
        const float px = ns == 1 ? 0.5f : sx[kk], py = ns == 1 ? 0.5f : sy[kk];
        const float u = ((x + px) / W * 2.f - 1.f) * CP[3] * CP[4], v = (1.f - (y + py) / H * 2.f) * CP[3] + CP[5];
        pile_sample(u, v, LG, 0, CP, LT, FA, CO, 0, &s, LS);
        sal[me] = 0.2126f * s.alb.x + 0.7152f * s.alb.y + 0.0722f * s.alb.z;
        // (the light as lf_comp sums it: the places in the flames, however many the pre-pass has, in equal shares;
        // the last of G4 is the ember bed's)
        const int ne = (int)(sizeof(s.G4) / sizeof(s.G4[0])) - 1;
        float lf = 0.f;
        for (int c = 0; c < ne; ++c) lf += s.G4[c];
        slt[me] = lf + 0.3f * s.G4[ne] + ca * (1.f + (s.code == 0.f ? fabsf(s.d4[2]) : 0.f));
    }
    __syncthreads();
    if (!in || kt != 0) return;
    float al = 0.f, lt = 0.f;
    for (int j = 0; j < syn; ++j) for (int i = 0; i < sxn; ++i) { al += sal[me + 32 * j + i]; lt += slt[me + 32 * j + i]; }
    const float e = __powf(fmaxf(al * lt, 0.f) / (ns * ns) + q0, 0.41667f);
    if (mode == 0) { qi[(size_t)y * W + x] = e; return; }
    const float fx = (x + 0.5f) * w / W - 0.5f, fy = (y + 0.5f) * h / H - 0.5f;
    const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    const float tx = fx - x0, ty = fy - y0;
    const int xa = min(max(x0, 0), w - 1), xb = min(max(x0 + 1, 0), w - 1), ya = min(max(y0, 0), h - 1), yb = min(max(y0 + 1, 0), h - 1);
    const float qb = (1.f - ty) * ((1.f - tx) * qi[ya * w + xa] + tx * qi[ya * w + xb])
                   + ty * ((1.f - tx) * qi[yb * w + xa] + tx * qi[yb * w + xb]);
    det[(size_t)y * W + x] = (unsigned char)fminf(fmaxf(128.5f + 96.f * log2f(e / fmaxf(qb, 1e-6f)), 0.f), 255.f);
}
//@fp copy end

// ------------------------------------------------------------------ the picture
// Light as it is up to the knee, then a long roll-off to white: t / (1 + t^p)^(1/p).  p = 1 is film's (and AgX's)
// long tail, which keeps a gradient several stops past white; a large p is a hard clip.
__device__ __forceinline__ float shoulder(float x, float p) {
    if (x < 0.5f) return x;
    const float t = (x - 0.5f) * 2.f;
    return 0.5f + 0.5f * t * __powf(1.f + __powf(t, p), -1.f / p);
}
// The same for a screen that goes on past white, to `top` (HDR): the same knee and the same roll-off, over the light there is room for.
__device__ __forceinline__ float shoulder_to(float x, float p, float top) {
    if (x < 0.5f) return x;
    const float t = (x - 0.5f) / (top - 0.5f);
    return 0.5f + (top - 0.5f) * t * __powf(1.f + __powf(t, p), -1.f / p);
}
// LIVE SHADOWS.  fp_soft with the pieces from a cell's own list (pm: lf_lv0), and what of the flames' light comes
// down through a grate's bottom bars (ub: the bed of embers lies on them).
__device__ float lv_fp(const float* __restrict__ FP, const float3 p, const float3 L, const float R, const unsigned* pm, const float ub)
{
    const float3 dl = sub3(L, p);
    const float len = sqrtf(dot3(dl, dl));
    float share = 1.f;
    if (FP[FP_W2] < 1e3f) {
        const float z2 = FP[FP_Z2], z1 = FP[FP_Z1];
        if ((p.z - z2) * (L.z - z2) < 0.f) {
            const float s = (z2 - p.z) / dl.z, w = R * s + 0.004f;
            share *= smooth(-w, w, fp_open_d(p.x + s * dl.x, p.y + s * dl.y, FP[FP_W2], FP[FP_H2], FP[FP_R2]));
        }
        if ((p.z - z1) * (L.z - z1) < 0.f) {
            const float s = (z1 - p.z) / dl.z, w = R * s + 0.004f;
            share *= smooth(-w, w, fp_open_d(p.x + s * dl.x, p.y + s * dl.y, FP[FP_W1], FP[FP_H1], FP[FP_R1]));
        }
        if (share < 1e-4f) return 0.f;
    }
    if (FP[FP_FY] < -1e-4f && p.y * L.y < 0.f) {
        const float s = -p.y / dl.y, x = p.x + s * dl.x, z = p.z + s * dl.z;
        if (fabsf(x) < FP[FP_BEDW] && z > FP[FP_BEDZ0] && z < FP[FP_BEDZ1]) {
            const float pch = FP[FP_GRIDP], gap = pch - FP[FP_GRIDW];
            if (pch < 1e-4f) return 0.f;
            const float open = fmaxf(gap - FP[FP_GRIDT] * fabsf(dl.x / dl.y), 0.f) / pch;
            const float q = x / pch, fx = fabsf(q - floorf(q) - 0.5f) * pch;
            const float sharp = fminf(fmaxf(1.f - FP[FP_GLOWS] * fminf(fabsf(p.y), fabsf(L.y)) / (FP[FP_GLOWH] * gap), 0.f), 1.f);
            share *= ub * (open * (1.f - sharp) + sharp * (fx < 0.5f * gap && open > 0.f ? 1.f : 0.f));
            if (share < 1e-4f) return 0.f;
        }
    }
    const int nb = (int)FP[(p.z < FP[FP_Z2] && L.z < FP[FP_Z2]) ? FP_NIN : FP_NBOX];
    const float il = 1.f / fmaxf(len * len, 1e-12f);
    float vis = 1.f;
    for (int w = 0; w < 3 && vis > 0.003f; ++w) {
        unsigned m = pm[w];
        while (m && vis > 0.003f) {
            const int b = 32 * w + __ffs((int)m) - 1;
            m &= m - 1u;
            if (b >= nb) { w = 3; break; }
            const float* B = FP + FP_BOX + 8 * b;
            const float3 oc = f3(B[0] - p.x, B[1] - p.y, B[2] - p.z);
            const float tq = fminf(fmaxf(dot3(oc, dl) * il, 0.f), 1.f);
            const float3 qv = sub3(oc, mul3(dl, tq));
            const float mm = R * tq + 0.004f;
            if (dot3(qv, qv) > 2.f * (B[3] * B[3] + B[4] * B[4] + B[5] * B[5] + mm * mm)) continue;
            const int sc = (int)B[7];
            if (sc % 10 == 6) {                                  // a slotted plate (fp_soft's own sum)
                if ((p.z - B[2]) * (L.z - B[2]) < 0.f) {
                    const float s = (B[2] - p.z) / dl.z, x = p.x + s * dl.x - B[0], y = p.y + s * dl.y - B[1];
                    const float a = R * s + 0.002f;
                    const float in = smooth(-a, a, B[3] - fabsf(x)) * smooth(-a, a, B[4] - fabsf(y));
                    if (in > 0.f) {
                        const float pch = 0.001f * (sc / 1000);
                        const float sl = fmaxf(0.001f * ((sc / 10) % 100) - 2.f * B[5] * fabsf(dl.x / dl.z), 0.f);
                        const float q1 = (x + a) / pch + 0.5f, n1 = floorf(q1), q0 = (x - a) / pch + 0.5f, n0 = floorf(q0);
                        const float i1 = n1 * sl + fminf(fmaxf((q1 - n1 - 0.5f) * pch, -0.5f * sl), 0.5f * sl);
                        const float i0 = n0 * sl + fminf(fmaxf((q0 - n0 - 0.5f) * pch, -0.5f * sl), 0.5f * sl);
                        const float rim = smooth(-a, a, B[4] - 0.014f - fabsf(y));
                        const float T = rim * (i1 - i0) / (2.f * a) + (1.f - rim) * 0.1f;
                        share *= 1.f - in * (1.f - T);
                    }
                }
                continue;
            }
            vis *= fp_piece_soft(B, p, dl, R, len);
        }
    }
    return share * (LV_LEAK + (1.f - LV_LEAK) * vis);
}
// How much of a ball of flame (radius R, at L) shows from p past the logs of the list lm and the place (pm).
__device__ float lv_vis(const float* __restrict__ LG, const float* __restrict__ FP, const bool fpk, const float3 p,
                        const float3 L, const float R, unsigned lm, const unsigned* pm, const float ub, const float leak)
{
    const float3 dl = sub3(L, p);
    const float len = sqrtf(dot3(dl, dl));
    float v = 1.f;
    while (lm && v > 0.003f) {
        const int j = __ffs((int)lm) - 1;
        lm &= lm - 1u;
        v *= log_soft(LG + 8 * j, p, dl, R, len);
    }
    float e = leak + (1.f - leak) * v;
    if (fpk) e *= lv_fp(FP, p, L, R, pm, ub);
    return e;
}
__device__ __forceinline__ float lv_law(const float3 n, const float3 dl, const float R) {
    const float r2 = dot3(dl, dl), ir = rsqrtf(r2 + 1e-9f), Rl = 2.56f * R * R;
    const float w = fminf(R * ir, 0.6f), cs = dot3(n, dl) * ir, cw = fmaxf((cs + w) / (1.f + w), 0.f), in = Rl / (r2 + Rl);
    return (cw * (1.f - in * in) + 0.5f * in * in) * 0.0625f / (r2 + Rl);
}
// THE BOUNCE LIGHT.  What a ray that leaves a place meets of what is built (not the logs: they move): its kind of
// surface, how far, which way it faces.  1 met something, 0 gone into the room.
__device__ __forceinline__ float3 gi_alb(const int m, const float* __restrict__ FP) {      // a material's own colour, by and large
    switch (m) {
        case 0: case 19: return f3(0.150f, 0.066f, 0.043f);
        case 1: return f3(0.20f, 0.175f, 0.135f);
        case 2: return f3(0.24f, 0.17f, 0.11f);
        case 4: return f3(FP[FP_TINT] * 0.9f, FP[FP_TINT + 1] * 0.9f, FP[FP_TINT + 2] * 0.9f);
        case 5: return f3(0.62f, 0.60f, 0.56f);
        case 6: return f3(0.13f, 0.12f, 0.11f);
        case 7: return f3(0.085f, 0.070f, 0.050f);
        case 8: return f3(0.19f, 0.175f, 0.155f);
        case 11: return f3(0.33f, 0.31f, 0.27f);
        case 13: return f3(0.16f, 0.075f, 0.050f);
        case 15: return f3(0.46f, 0.42f, 0.34f);
        case 16: return f3(0.45f, 0.29f, 0.11f);
        case 17: return f3(0.055f, 0.080f, 0.050f);
        case 18: return f3(0.12f, 0.045f, 0.020f);
        case 20: return f3(0.22f, 0.14f, 0.075f);
        case 22: return f3(0.22f, 0.20f, 0.18f);
        case 23: case 25: return f3(0.16f, 0.11f, 0.07f);
        case 29: return f3(0.22f, 0.19f, 0.15f);
        case 30: return f3(0.075f, 0.042f, 0.024f);
        case 10: case 31: return f3(0.42f, 0.27f, 0.085f);
        case 26: case 27: return f3(0.095f, 0.055f, 0.040f);
        default: return f3(0.035f, 0.034f, 0.034f);              // iron, steel, slate, glass
    }
}
__device__ bool gi_hit(const float* __restrict__ FP, const float3 o, const float3 d, float* tb, float3* nb, float3* ab)
{
    float t = 1e9f; float3 n = f3(0.f, 1.f, 0.f); int m = -1; float dk = 1.f;
    const float fy = FP[FP_KIND] > 0.5f ? FP[FP_FY] : 0.f;
    if (d.y < -1e-6f) {
        const float t0 = -o.y / d.y, x = o.x + d.x * t0, z = o.z + d.z * t0;
        if (t0 > 1e-4f && fy < -1e-4f && fabsf(x) < FP[FP_BEDW] && z > FP[FP_BEDZ0] && z < FP[FP_BEDZ1]) { t = t0; m = 100; }
        const float t1 = (fy - o.y) / d.y;
        if (t1 > 1e-4f && t1 < t) {
            t = t1; const float hx = o.x + d.x * t1, hz = o.z + d.z * t1;
            m = FP[FP_KIND] < 0.5f ? 27 : (int)FP[(FP[FP_W2] < 1e3f && hz > FP[FP_Z2]) ? FP_MHEARTH : FP_MFLOOR];
            if (hx * hx + hz * hz < 0.09f && fy > -1e-4f) m = 101;      // (ash)
        }
    }
    if (FP[FP_KIND] < 0.5f) {
        if (d.z < -1e-6f) { const float tw = (ZWALL - o.z) / d.z; if (tw > 1e-4f && tw < t) { t = tw; n = f3(0.f, 0.f, 1.f); m = 26; } }
    } else {
        if (FP[FP_W2] < 1e3f && fabsf(d.z) > 1e-6f) {
            const float zz[2] = {FP[FP_Z2], FP[FP_Z1]}; const int wi[2] = {FP_W2, FP_W1};
            for (int q = 0; q < 2; ++q) {
                const float s = (zz[q] - o.z) / d.z;
                if (s <= 1e-4f || s >= t) continue;
                const float x = o.x + d.x * s, y = o.y + d.y * s;
                if (fp_open(x, y, FP[wi[q]], FP[wi[q] + 1], FP[wi[q] + 2])) continue;
                const float e = fmaxf(fabsf(x) - FP[wi[q]], y - FP[wi[q] + 1]);
                t = s; n = f3(0.f, 0.f, d.z < 0.f ? 1.f : -1.f);
                m = q ? (int)FP[FP_MPLATE] : (int)FP[e < FP[FP_BAND1] ? FP_MFRONT : (e < FP[FP_BAND1] + FP[FP_BAND2] ? FP_MSURR : FP_MWALL)];
                if (d.z > 0.f) dk = 0.4f;                        // (its back: sooted)
            }
        }
        if (FP[FP_W2] < 1e3f) for (int q = 0; q < 2; ++q) {      // the cheeks: |x| = c0 + s z
            const float zb = q ? FP[FP_Z0] : FP[FP_Z1], zf = q ? FP[FP_Z1] : FP[FP_Z2], wb = q ? FP[FP_W0] : FP[FP_W1], wf = q ? FP[FP_W1] : FP[FP_W2];
            if (zf - zb < 1e-4f) continue;
            const float sl = (wf - wb) / (zf - zb), c0 = wb - sl * zb, k = rsqrtf(1.f + sl * sl);
            for (int g = 0; g < 2; ++g) {
                const float sg = g ? -1.f : 1.f, den = sg * d.x - sl * d.z;
                if (den < 1e-6f) continue;                       // (only from within)
                const float s = (c0 + sl * o.z - sg * o.x) / den, z = o.z + d.z * s;
                if (s <= 1e-4f || s >= t || z < zb || z > zf) continue;
                t = s; n = f3(-sg * k, 0.f, sl * k); m = (int)FP[q ? FP_MCHA : FP_MCHB]; dk = 1.f;
            }
        }
        if (FP[FP_HASBACK] > 0.5f) {
            if (FP[FP_VBK] > 0.f) {
                const float kl = FP[FP_VBK], kr = FP[FP_VKR], xc = FP[FP_VX];
                const float dr = d.z - kr * d.x, dl = d.z + kl * d.x;
                const float sr = fabsf(dr) > 1e-7f ? (FP[FP_Z0] + kr * (o.x - xc) - o.z) / dr : -1.f, sl = fabsf(dl) > 1e-7f ? (FP[FP_Z0] - kl * (o.x - xc) - o.z) / dl : -1.f;
                if (sr > 1e-4f && sr < t && o.x + d.x * sr >= xc) { t = sr; const float k = rsqrtf(1.f + kr * kr); n = f3(-kr * k, 0.f, k); m = (int)FP[FP_MBACKR]; dk = 1.f; }
                if (sl > 1e-4f && sl < t && o.x + d.x * sl < xc) { t = sl; const float k = rsqrtf(1.f + kl * kl); n = f3(kl * k, 0.f, k); m = (int)FP[FP_MBACK]; dk = 1.f; }
            } else if (d.z < -1e-6f) {
                const float s = (FP[FP_Z0] - o.z) / d.z;
                if (s > 1e-4f && s < t) { t = s; n = f3(0.f, 0.f, 1.f); m = (int)FP[FP_MBACK]; dk = 1.f; }
            }
        }
        const float idd = 1.f / dot3(d, d);
        for (int b = 0, nq = (int)FP[FP_NBOX]; b < nq; ++b) {
            const float* B = FP + FP_BOX + 8 * b;
            const float3 oc = f3(B[0] - o.x, B[1] - o.y, B[2] - o.z), qv = sub3(oc, mul3(d, fmaxf(dot3(oc, d) * idd, 0.f)));
            if (dot3(qv, qv) > 1.02f * (B[3] * B[3] + B[4] * B[4] + B[5] * B[5])) continue;
            float tt; float3 nn;
            if (fp_piece_hit(B, o, d, t, &tt, &nn)) { t = tt; n = nn; m = (int)B[6]; dk = 1.f; }
        }
    }
    if (m < 0 || t > 12.f) return false;
    float3 c = m >= 100 ? f3(0.17f, 0.16f, 0.15f) : gi_alb(m, FP);
    if (FP[FP_KIND] > 0.5f && FP[FP_W2] < 1e3f && o.z + d.z * t < FP[FP_Z1] + 0.02f && m < 100) dk *= 0.55f;   // (the firebox: sooted)
    *tb = t; *nb = n; *ab = mul3(c, dk);
    return true;
}
// lf_gi0: nr rays from each cell of the picture's map (lf_lv0's spots, the way the cell faces), spread as a matt face
// gathers light, added up in ac: for the light of the flames' left, middle and right (LT: the places) what comes back
// off what is built, in colour; ac[3 n + i].w etc: how much of its view is the room (it returns a little of the fire's
// light, bounce, and gives its own).  From nothing at first (zero).
extern "C" __global__
void lf_gi0(const float4* __restrict__ s0, const h4* __restrict__ nc, const float* __restrict__ CP, const float* __restrict__ LT,
            float4* __restrict__ ac, const int ws, const int hs, const int nr, const int from, const int zero, const int Y0)
{
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, cy = Y0 + blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= ws || cy >= hs) return;
    const int i = cy * ws + cx, N = ws * hs;
    float4 A[3]; for (int c = 0; c < 3; ++c) A[c] = zero ? make_float4(0.f, 0.f, 0.f, 0.f) : ac[c * N + i];
    const float4 pp = s0[i];
    if (pp.w < 0.5f) {
        const float* FP = CP + FP_AT;
        const float4 q = ld4(nc[i]);
        const float3 n = norm3(f3(q.x, q.y, q.z)), p = add3(f3(pp.x, pp.y, pp.z), mul3(n, 0.003f));
        const float3 t1 = norm3(fabsf(n.y) < 0.9f ? cross3(f3(0.f, 1.f, 0.f), n) : cross3(f3(1.f, 0.f, 0.f), n)), t2 = cross3(n, t1);
        const float Rl2 = LT[3 * (NCH + 3) + 1];
        const float r0 = hash1(cx, cy, 881u), r1 = hash1(cx, cy, 882u);
        const float3 Lp[3] = {f3(LT[0], 0.5f * (LT[1] + LT[10]), LT[2]), f3(LT[3], 0.4f * (LT[4] + LT[13] + 0.5f * LT[19]), LT[5]), f3(LT[6], 0.5f * (LT[7] + LT[16]), LT[8])};
        for (int k = from; k < from + nr; ++k) {
            float a = r0 + (k + 0.5f) * 0.7548776662f, b = r1 + (k + 0.5f) * 0.5698402910f;
            a -= floorf(a); b -= floorf(b);
            const float sr = sqrtf(a), ph = 6.2831853f * b;
            const float3 d = add3(add3(mul3(t1, sr * cosf(ph)), mul3(t2, sr * sinf(ph))), mul3(n, sqrtf(fmaxf(1.f - a, 1e-4f))));
            float t; float3 hn, al;
            if (!gi_hit(FP, p, d, &t, &hn, &al)) {
                A[0].w += 1.f;
                const float up = 0.3f + 0.7f * fmaxf(d.y, 0.f) + 0.3f * fmaxf(d.z, 0.f);
                A[1].w += up;
                const float rb = FP[FP_BOUNCE] * 1.5f / (1.f + (p.x * p.x + (p.y - 0.3f) * (p.y - 0.3f)) * FP[FP_BREACH]);
                for (int c = 0; c < 3; ++c) { A[c].x += rb; A[c].y += 0.92f * rb; A[c].z += 0.8f * rb; }
                continue;
            }
            const float3 h = add3(add3(p, mul3(d, t)), mul3(hn, 0.004f));
            for (int c = 0; c < 3; ++c) {
                const float3 dl = sub3(Lp[c], h);
                const float r2 = dot3(dl, dl), cs = dot3(hn, dl) * rsqrtf(r2 + 1e-9f);
                if (cs <= 0.f) continue;
                float e = cs * 0.0625f / (r2 + Rl2);
                if (e < 2e-5f) continue;
                if (FP[FP_KIND] > 0.5f) e *= fp_shadow(FP, h, Lp[c]);
                A[c].x += e * al.x; A[c].y += e * al.y; A[c].z += e * al.z;
            }
        }
        A[2].w = (float)(from + nr);
    }
    for (int c = 0; c < 3; ++c) ac[c * N + i] = A[c];
}
// lf_gi1: what lf_gi0 has gathered so far, evened over the neighbours that lie in the same face: T[3 n + i] (half floats):
// the bounce of the flames' left, middle and right; T[0].w how open to the room (1 a wall in the open), T[1].w its fill.
extern "C" __global__
void lf_gi1(const float4* __restrict__ ac, const float4* __restrict__ s0, const h4* __restrict__ nc, h4* __restrict__ T, const int ws, const int hs)
{
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, cy = blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= ws || cy >= hs) return;
    const int i = cy * ws + cx, N = ws * hs;
    const float4 pp = s0[i]; float4 q = ld4(nc[i]);
    { const float3 u = norm3(f3(q.x, q.y, q.z)); q.x = u.x; q.y = u.y; q.z = u.z; }
    float4 S[3]; float sw = 0.f;
    for (int c = 0; c < 3; ++c) S[c] = make_float4(0.f, 0.f, 0.f, 0.f);
    for (int dy = -3; dy <= 3; ++dy) for (int dx = -3; dx <= 3; ++dx) {
        const int x = cx + dx, y = cy + dy;
        if (x < 0 || y < 0 || x >= ws || y >= hs) continue;
        const int j = y * ws + x;
        const float4 pj = s0[j]; float4 qj = ld4(nc[j]);
        { const float3 u = norm3(f3(qj.x, qj.y, qj.z)); qj.x = u.x; qj.y = u.y; qj.z = u.z; }
        if (pj.w >= 0.5f || ac[2 * N + j].w < 0.5f) continue;
        const float nd = q.x * qj.x + q.y * qj.y + q.z * qj.z;
        const float pd = fabsf((pj.x - pp.x) * q.x + (pj.y - pp.y) * q.y + (pj.z - pp.z) * q.z);
        const float w = expf(-(dx * dx + dy * dy) * 0.16f) * (0.001f + smooth(0.6f, 0.95f, nd)) * (0.001f + smooth(0.02f, 0.004f, pd)) / ac[2 * N + j].w;
        for (int c = 0; c < 3; ++c) { const float4 a = ac[c * N + j]; S[c].x += w * a.x; S[c].y += w * a.y; S[c].z += w * a.z; if (c < 2) S[c].w += w * a.w; }
        sw += w * ac[2 * N + j].w;
    }
    const float k = sw > 1e-9f ? 1.f / sw : 0.f;
    // (what comes back comes back again: once more round at the place's own mean, a sixth)
    for (int c = 0; c < 3; ++c) T[c * N + i] = pk4(make_float4(1.18f * k * S[c].x, 1.18f * k * S[c].y, 1.18f * k * S[c].z, k * S[c].w));
}
// lf_gi2 (every frame): the bounce light as the flames are now, a cell 4 half floats: colour, how open to the room.
extern "C" __global__
void lf_gi2(const h4* __restrict__ T, const float4* __restrict__ phi, h4* __restrict__ O, const int N)
{
    const int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= N) return;
    const float4 a = ld4(T[i]), b = ld4(T[N + i]), c = ld4(T[2 * N + i]);
    const float lk = phi[LV_PAR + 5].w;
    const float4 l0 = phi[4], l1 = phi[5], l2 = phi[6], l3 = phi[12], l4 = phi[13], l5 = phi[14], l6 = phi[15];
    O[i] = pk4(make_float4(lk * (a.x * (l0.x + l3.x) + b.x * (l1.x + l4.x + l6.x) + c.x * (l2.x + l5.x)),
                           lk * (a.y * (l0.y + l3.y) + b.y * (l1.y + l4.y + l6.y) + c.y * (l2.y + l5.y)),
                           lk * (a.z * (l0.z + l3.z) + b.z * (l1.z + l4.z + l6.z) + c.z * (l2.z + l5.z)), b.w));
}
// lf_lvs (every frame; one block of LSK threads): each window's light (lf_chain: phi[LV_ST + k]) made a source in
// the scene: in the fire's depth, never inside a log (the flame is round the wood: out, and rather up), nor in the
// floor; as big as its light is spread; and its shares of the seven places, by where on the screen it is
// (lf_chain's own rule).  Then, a place a thread: the place's light over what the sources hold of it.
extern "C" __global__
void lf_lvs(float4* phi, const float* __restrict__ LG, const int nl, const float* __restrict__ CP, const int w2, const int h2,
            const float dz)
{
    __shared__ float sl[LSK], sq[LSK][NCH];
    const int k = threadIdx.x;
    const float4 gp = phi[LV_PAR + 1], zp = phi[LV_PAR + 2];
    const int ns = min((int)gp.x * (int)gp.y, LSK);
    float l = 0.f, q[NCH];
    for (int j = 0; j < NCH; ++j) q[j] = 0.f;
    if (k < ns) {
        const float4 st = phi[LV_ST + k];
        const float4 bx = phi[LV_PAR];
        const int gx = (int)gp.x, gy = (int)gp.y;
        const float asp = CP[4];
        float u = (bx.x + (k % gx + 0.5f) * bx.z / gx) / w2, v = (bx.y + (k / gx + 0.5f) * bx.w / gy) / h2, r2 = 0.f;
        l = fmaxf(st.z, 0.f);
        if (l > 1e-12f) { u = st.x / (l * asp); v = st.y / l; r2 = fmaxf(st.w / l, 0.f); }
        // (the flames are a depth of fire, not a sheet: the windows stand at different depths of it, each at its own)
        const float zs = zp.x + dz * 0.5f * (float)((k * 7 + 3) % 5 - 2);
        const float t = CP[2] - zs;
        float3 L = f3(CP[0] + (u * 2.f - 1.f) * CP[3] * CP[4] * t, CP[1] + ((1.f - v * 2.f) * CP[3] + CP[5]) * t, zs);
        const float R = fminf(fmaxf(zp.y * 2.f * CP[3] * t * sqrtf(r2), zp.z), zp.w);
        for (int j = 0; j < nl; ++j) if (LG[8 * j + 7] > 0.f) {
            const float* G = LG + 8 * j;
            const float3 a = f3(G[0], G[1], G[2]), w = f3(G[3], G[4], G[5]);
            const float sa = fminf(fmaxf(dot3(sub3(L, a), w), 0.f), G[6]);
            const float3 c0 = add3(a, mul3(w, sa));
            float3 dq = sub3(L, c0);
            const float need = G[7] + 0.5f * R;
            if (dot3(dq, dq) < need * need) {
                dq.y += 0.5f * need;
                L = add3(c0, mul3(dq, need * rsqrtf(dot3(dq, dq) + 1e-12f)));
            }
        }
        L.y = fmaxf(L.y, 0.5f * R);
        phi[LV_SRC + 3 * k] = make_float4(L.x, L.y, L.z, R);
        const float s2 = phi[23].x;
        float qs = 0.f;
        for (int j = 0; j < NCH; ++j) {
            const float du = (u - phi[16 + j].x) * asp, dv = v - phi[16 + j].y;
            const float tt = 1.f / (du * du + dv * dv + s2);
            q[j] = tt * tt; qs += q[j];
        }
        for (int j = 0; j < NCH; ++j) q[j] /= qs;
        phi[LV_SRC + 3 * k + 1] = make_float4(l, q[0], q[1], q[2]);
        phi[LV_SRC + 3 * k + 2] = make_float4(q[3], q[4], q[5], q[6]);
    }
    sl[k] = l;
    for (int j = 0; j < NCH; ++j) sq[k][j] = q[j];
    __syncthreads();
    if (k < NCH) {
        float S = 0.f, T = 0.f;
        for (int j = 0; j < ns; ++j) { S += sl[j] * sq[j][k]; T += sl[j]; }
        const float4 pc = phi[k < 3 ? 4 + k : 9 + k];
        const float ph = fmaxf(0.2126f * pc.x + 0.7152f * pc.y + 0.0722f * pc.z, 0.f);
        float* qc = (float*)(phi + LV_QC);
        const bool has = S > 1e-4f * T && T > 1e-12f;
        qc[k] = has ? ph / S : 0.f;                              // (the place's light a unit of the sources' share of it)
        qc[8 + k] = has ? 0.f : ph;                              // (a place no source is near: its light, unshadowed)
        qc[16 + k] = ph;
    }
    __syncthreads();
    if (k < ns) {   // a source's own light, in colour: its share of each place's (what is built is lit by it, pixel by pixel)
        const float* qc = (const float*)(phi + LV_QC);
        float3 w = make_float3(0.f, 0.f, 0.f);
        for (int j = 0; j < NCH; ++j) {
            const float4 pc = phi[j < 3 ? 4 + j : 9 + j];
            const float ph = fmaxf(qc[16 + j], 1e-12f), f = l * q[j] * qc[j] / ph + qc[8 + j] / (ph * ns);
            w.x += f * pc.x; w.y += f * pc.y; w.z += f * pc.z;
        }
        phi[LV_W + k] = make_float4(w.x, w.y, w.z, 0.2126f * w.x + 0.7152f * w.y + 0.0722f * w.z);
    }
    if (k == 0) phi[LV_PAR + 3].w = 1.f;                         // (the windows' light has been eased from: lf_chain)
}
// lf_lv0 (after a trace): a cell of LSC x LSC pixels: the spot its pixel shows, moved a little towards the eye (off
// the surface it is on: no normal is kept), what it is (g3's code), and which logs and which of the place's pieces
// can come between it and any of the flames: a log as three balls along it, a piece by fp_between, with the ball
// round the windows' box as it is now and as far as it can have grown before the cells are found again (BX: the
// fire's depth; what to add to the ball's radius: a source's own, and its being pushed out of a log; the depth the
// sources stand through; how far towards its widest the box can have got).  And the cell's baked light:
// ld = the seven places' (g1, g5), li = what of it is not the flames' own (gi: the same pre-pass with the places
// out of reach and no logs, hi = there is one), both over the same pixels of the cell: every second one, those at
// the spot's own depth.
extern "C" __global__
void lf_lv0(const h4* __restrict__ g2, const h4* __restrict__ g3, const float* __restrict__ LG, const int nl,
            const float* __restrict__ CP, float4* __restrict__ s0, unsigned* __restrict__ mk,
            const int W, const int H, const float* __restrict__ BX, const float4* __restrict__ phi, const int w2, const int h2,
            const h4* __restrict__ g1, const h4* __restrict__ g5, const uint2* __restrict__ g6, const int hi,
            h4* __restrict__ ld, h4* __restrict__ li)
{
    const int ws = (W + LSC - 1) / LSC, hs = (H + LSC - 1) / LSC;
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, cy = blockIdx.y * blockDim.y + threadIdx.y;
    if (cx >= ws || cy >= hs) return;
    const int px = min(cx * LSC + LSC / 2, W - 1), py = min(cy * LSC + LSC / 2, H - 1);
    const float z = ld4(g2[py * W + px]).x, zz = ld4(g3[py * W + px]).x < 0.5f ? un6z(g6[py * W + px]) : z, t = CP[2] - zz;
    const float u = ((px + 0.5f) / W * 2.f - 1.f) * CP[3] * CP[4], v = (1.f - (py + 0.5f) / H * 2.f) * CP[3] + CP[5];
    float3 p = f3(CP[0] + u * t, CP[1] + v * t, zz);
    p = add3(p, mul3(norm3(f3(-u, -v, 1.f)), 0.006f));
    const float* FP = CP + FP_AT;
    const float4 bf = phi[LV_PAR], bw = phi[LV_PAR + 4];
    const float bx0 = bf.x + BX[3] * (bw.x - bf.x), bx1 = bf.x + bf.z + BX[3] * (bw.x + bw.z - bf.x - bf.z);
    const float by0 = bf.y + BX[3] * (bw.y - bf.y), by1 = bf.y + bf.w + BX[3] * (bw.y + bw.w - bf.y - bf.w);
    const float tb = CP[2] - BX[0];
    const float sx0 = CP[0] + (bx0 / w2 * 2.f - 1.f) * CP[3] * CP[4] * tb, sx1 = CP[0] + (bx1 / w2 * 2.f - 1.f) * CP[3] * CP[4] * tb;
    const float sy1 = CP[1] + ((1.f - by0 / h2 * 2.f) * CP[3] + CP[5]) * tb, sy0 = CP[1] + ((1.f - by1 / h2 * 2.f) * CP[3] + CP[5]) * tb;
    const float3 C = f3(0.5f * (sx0 + sx1), 0.5f * (sy0 + sy1), BX[0]);
    const float Rb = sqrtf(0.25f * ((sx1 - sx0) * (sx1 - sx0) + (sy1 - sy0) * (sy1 - sy0)) + BX[2] * BX[2]) + BX[1];
    unsigned pm[3] = {0u, 0u, 0u}, lm = 0u;
    if (FP[FP_KIND] > 0.5f) fp_between(FP, p, C, Rb, pm);
    const float3 pc = sub3(C, p);
    const float pc2 = fmaxf(dot3(pc, pc), 1e-12f), il = 1.f / pc2, kq = Rb * rsqrtf(pc2);
    const float kk = kq < 0.98f ? kq * rsqrtf(1.f - kq * kq) * rsqrtf(pc2) : 0.f;
    for (int j = 0; j < nl && j < 32; ++j) if (LG[8 * j + 7] > 0.f) {
        const float* G = LG + 8 * j;
        if (kq >= 0.98f) { lm |= 1u << j; continue; }            // (the spot is in among the flames: any of them)
        const float rb = sqrtf(G[6] * G[6] * (1.f / 36.f) + G[7] * G[7]);
        for (int n = 0; n < 3; ++n) {
            const float sa = G[6] * (2 * n + 1) * (1.f / 6.f);
            const float3 oc = f3(G[0] + G[3] * sa - p.x, G[1] + G[4] * sa - p.y, G[2] + G[5] * sa - p.z);
            const float t0 = dot3(oc, pc) * il, h = sqrtf(fmaxf(dot3(oc, oc) - t0 * t0 * pc2, 0.f));
            const float sq = fminf(fmaxf(t0 + h * kk, 0.f), 1.f);
            const float3 qv = sub3(oc, mul3(pc, sq));
            const float rr = rb + Rb * sq + 0.01f;
            if (dot3(qv, qv) <= rr * rr) { lm |= 1u << j; break; }
        }
    }
    const int i = cy * ws + cx;
    const float code = ld4(g3[py * W + px]).x;
    s0[i] = make_float4(p.x, p.y, p.z, code);
    mk[4 * i] = lm; mk[4 * i + 1] = pm[0]; mk[4 * i + 2] = pm[1]; mk[4 * i + 3] = pm[2];
    float d[NCH] = {0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f}, ii[3] = {0.f, 0.f, 0.f}, wn = 0.f;
    const bool built = code < 0.5f;                               // (what is built, the floor: its own way of facing)
    for (int n = 0; n < LSC * LSC / 2; ++n) {
        const int oy = n / (LSC / 2), ox = 2 * (n % (LSC / 2)) + (oy & 1);
        const int q = min(cy * LSC + oy, H - 1) * W + min(cx * LSC + ox, W - 1);
        if (fabsf(ld4(g2[q]).x - z) > 0.03f) continue;
        const float4 B = ld4(g1[q]), B2 = ld4(g5[q]);
        d[0] += B.x; d[1] += B.y; d[2] += B.z; d[3] += B2.x; d[4] += B2.y; d[5] += B2.z; d[6] += B2.w;
        if (built) { const float3 I = un6n(g6[q]); ii[0] += I.x; ii[1] += I.y; ii[2] += I.z; }
        wn += 1.f;
    }
    wn = 1.f / fmaxf(wn, 1.f);
    ld[2 * i] = pk4(make_float4(d[0] * wn, d[1] * wn, d[2] * wn, d[3] * wn));
    ld[2 * i + 1] = pk4(make_float4(d[4] * wn, d[5] * wn, d[6] * wn, 0.f));
    li[i] = pk4(make_float4(ii[0] * wn, ii[1] * wn, ii[2] * wn, 0.f));
}
// lf_lv1 (every frame): a cell's M.  Its baked light of each place (ld; less what is not the flames' own, li: no
// shadow of theirs falls on that) is shared among the sources by the places' shares; each source that
// has more than the least share of it is looked for from the spot (lv_vis), the rest take the others' answer.
// V = what shows of the flames' own, over all of the flames' own (lf_comp); M = the same of all the light (lf_meter).  turns > 1: only every turns-th cell, those of this phase (the
// launch 1 / turns as high).  skip: a cell whose flames' own light is less than this x the room's return on it: M = 1.
extern "C" __global__
void lf_lv1(const float4* __restrict__ s0, const unsigned* __restrict__ mk, const h4* __restrict__ li,
            const h4* __restrict__ ld, const float* __restrict__ LG,
            const float* __restrict__ CP, float4* phi, const int W, const int H, const int turns, const int phase, const float skip,
            const h4* __restrict__ gic)
{
    const int ws = (W + LSC - 1) / LSC, hs = (H + LSC - 1) / LSC;
    const int cx = blockIdx.x * blockDim.x + threadIdx.x, ty = blockIdx.y * blockDim.y + threadIdx.y;
    // (in turns: the launch is 1 / turns as high, and a thread's cell is every turns-th one of its COLUMN, a column on
    // one further down: each frame's cells lie on slanting lines, every cell has its turn, and the 32 threads that
    // run as one are 32 cells side by side, with the same work to do: every turns-th of a ROW was 32 cells spread
    // three times as wide, most of them waiting for the few with work, and a third of the cells cost over half)
    const int cy = turns <= 1 ? ty : turns * ty + (cx + phase) % turns;
    if (cx >= ws || cy >= hs) return;
    const int i = cy * ws + cx;
    h4* mh = (h4*)(phi + LV_MAP);
    const float4 pp = s0[i];
    const float4 D0 = ld4(ld[2 * i]), D1 = ld4(ld[2 * i + 1]);
    float d[NCH] = {D0.x, D0.y, D0.z, D0.w, D1.x, D1.y, D1.z};
    const float* qc = (const float*)(phi + LV_QC);
    const float4 pq = phi[LV_PAR + 3];
    const float4 gp = phi[LV_PAR + 1];
    if (pp.w < 0.5f) {
        // (what is built, and the floor: each source by the light's own law; M = the light it has now over the light
        // the pre-pass has it by, which is what lf_meter reads)
        const float4 nq = ld4(li[i]), I = ld4(gic[i]);
        const float3 n = norm3(f3(nq.x, nq.y, nq.z)), p = f3(pp.x, pp.y, pp.z);
        const float lk = pp.w > -0.5f ? phi[LV_PAR + 5].w : 1.f;
        float bk = 0.f;
        bk = d[0] * (qc[16] + qc[19]) + d[1] * (qc[17] + qc[20] + qc[22]) + d[2] * (qc[18] + qc[21]);
        const int ns = min((int)gp.x * (int)gp.y, LSK);
        float a[LSK], sa = 0.f;
        for (int k = 0; k < ns; ++k) {
            const float4 L = phi[LV_SRC + 3 * k];
            a[k] = phi[LV_W + k].w * lv_law(n, f3(L.x - p.x, L.y - p.y, L.z - p.z), L.w); sa += a[k];
        }
        const float yi = 0.2126f * I.x + 0.7152f * I.y + 0.0722f * I.z;
        float V = 1.f;
        if (sa > 1e-7f) {
            const float* FP = CP + FP_AT;
            const bool fpk = FP[FP_KIND] > 0.5f;
            const unsigned lm = mk[4 * i], pm[3] = {mk[4 * i + 1], mk[4 * i + 2], mk[4 * i + 3]};
            const float thr = pq.z * sa;
            float se = 0.f, sv = 0.f;
            for (int k = 0; k < ns; ++k) if (a[k] > thr) {
                const float4 Ls = phi[LV_SRC + 3 * k];
                se += a[k]; sv += a[k] * lv_vis(LG, FP, fpk, p, f3(Ls.x, Ls.y, Ls.z), Ls.w, lm, pm, pq.x, LV_LEAK);
            }
            V = se > 1e-12f ? sv / se : 1.f;
        }
        mh[i] = pk4(make_float4(V, pp.z, fminf((lk * sa * V + yi) / fmaxf(bk, 1e-9f), 50.f), 1.f));
        return;
    }
    float ind = 0.f;
    if (false) {   // (the room's return and the hearth's, as the pre-pass's room hook shares them among the places)
        const float4 I = ld4(li[i]);
        const float ic[NCH] = {I.x, I.y, I.z, I.x, I.y, I.z, I.y};
        for (int c = 0; c < NCH; ++c) { const float ii = fminf(ic[c], d[c]); d[c] -= ii; ind += ii * qc[16 + c]; }
    }
    float g[NCH], tot = 0.f, lit = 0.f;
    for (int c = 0; c < NCH; ++c) { g[c] = d[c] * qc[c]; const float f = d[c] * qc[8 + c]; tot += f; lit += f; }
    const int ns = min((int)gp.x * (int)gp.y, LSK);
    float a[LSK], sa = 0.f;
    for (int k = 0; k < ns; ++k) {
        const float4 wa = phi[LV_SRC + 3 * k + 1], wb = phi[LV_SRC + 3 * k + 2];
        a[k] = wa.x * (g[0] * wa.y + g[1] * wa.z + g[2] * wa.w + g[3] * wb.x + g[4] * wb.y + g[5] * wb.z + g[6] * wb.w);
        sa += a[k];
    }
    if (tot + sa < 1e-7f || tot + sa < skip * ind) { mh[i] = pk4(make_float4(1.f, pp.z, 1.f, 0.f)); return; }   // (.w 0: not worked out)
    const float* FP = CP + FP_AT;
    const bool fpk = FP[FP_KIND] > 0.5f;
    const float3 p = f3(pp.x, pp.y, pp.z);
    const unsigned lm = mk[4 * i], pm[3] = {mk[4 * i + 1], mk[4 * i + 2], mk[4 * i + 3]};
    const float thr = pq.z * sa;
    float se = 0.f, sv = 0.f, rest = 0.f;
    for (int k = 0; k < ns; ++k) {
        if (a[k] <= thr) { rest += a[k]; continue; }
        const float4 Ls = phi[LV_SRC + 3 * k];
        const float v = lv_vis(LG, FP, fpk, p, f3(Ls.x, Ls.y, Ls.z), Ls.w, lm, pm, pq.x, 0.12f);
        se += a[k]; sv += a[k] * v;
    }
    const float mv = se > 1e-12f ? sv / se : 1.f, den = tot + sa;
    float V = den > 1e-9f ? (lit + sv + rest * mv) / den : 1.f;
    if (pq.y != 1.f) V = __powf(fmaxf(V, 0.f), pq.y);
    V = fminf(V, 1.f);
    mh[i] = pk4(make_float4(V, pp.z, (V * den + ind) / fmaxf(den + ind, 1e-9f), 1.f));
}
// The picture's exposure of what the fire lights (owner, 22 Dec: "the bricks would almost always be visible when a
// real flame was showing").  The fire's light is right for a camera exposed for the flames, and by it a sooty brick
// a metre off is black; an eye opens up to it.  lf_comp lifts the fire's light on things where it is dim (x L) and
// leaves it where it is bright; here L is metered, a frame at a time, off a 32 x 32 grid of what is built round the
// fire (code 0: not the wood, not the bed, not the night): for eight lifts from 1 to the most, what the typical
// brightness would be (the mean of the roots, squared) and the brightest; L is the lift at which the typical reaches
// its target (less for a fire that lights the place less: phi[10].w of the way), or the brightest its cap if that is
// less, followed slowly.  phi[9] = (typical, brightest, 1 / knee, most lift), phi[10] = (LIGHT_EASE_S / the seconds
// it takes, the lift at a fire's laying, P_LIGHT at the default Hearth light, how far it follows); phi[8] = (log L,
// L, the knee's factor on lf_comp's light, 1).  One block.
extern "C" __global__
void lf_meter(const h4* __restrict__ g0, const h4* __restrict__ g1, const h4* __restrict__ g3,
              float4* __restrict__ phi, const float* __restrict__ P, const float* __restrict__ L, const int W, const int H,
              const h4* __restrict__ g5)
{
    __shared__ float ssum[8];
    __shared__ int smax[8];
    __shared__ float scnt;
    const int tid = threadIdx.y * 32 + threadIdx.x;
    if (tid == 0) { for (int j = 0; j < 8; ++j) { ssum[j] = 0.f; smax[j] = 0; } scnt = 0.f; }
    __syncthreads();
    const float4 xc = phi[9], xa = phi[10];
    const float lmax = logf(fmaxf(xc.w, 1.f)), lstep = lmax / 7.f;   // (most lift 1: no lift at all, to the bit)
    float wsum[8] = {0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f}, wmax[8] = {0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f, 0.f}, wcnt = 0.f;
    {
        const int x = min((int)((threadIdx.x + 0.5f) * W / 32.f), W - 1), y = min((int)((threadIdx.y + 0.5f) * H / 32.f), H - 1);
        const float code = ld4(g3[y * W + x]).x;
        const float4 A = ld4(g0[y * W + x]);
        const float a = 0.2126f * A.x + 0.7152f * A.y + 0.0722f * A.z;
        if (code > -0.5f && code < 0.5f && a > 1e-4f) {
            const float4 B = ld4(g1[y * W + x]), B2 = ld4(g5[y * W + x]);
            const float b[NCH] = {B.x, B.y, B.z, B2.x, B2.y, B2.z, B2.w};
            float yl = 0.f;
            for (int j = 0; j < 3; ++j) { const float4 a4 = phi[4 + j], b4 = phi[12 + j], q = make_float4(a4.x + b4.x + (j == 1 ? phi[15].x : 0.f), a4.y + b4.y + (j == 1 ? phi[15].y : 0.f), a4.z + b4.z + (j == 1 ? phi[15].z : 0.f), 0.f); yl += b[j] * (0.2126f * q.x + 0.7152f * q.y + 0.0722f * q.z); }
            if (phi[LV_PAR + 1].w > 0.5f)                         // (live shadows: the flames' light as lf_comp shows it)
                yl *= ld4(((const h4*)(phi + LV_MAP))[min(y / LSC, (H + LSC - 1) / LSC - 1) * ((W + LSC - 1) / LSC) + min(x / LSC, (W + LSC - 1) / LSC - 1)]).z;
            {   // (and the embers' light, as lf_comp has it)
                const float3 el = lut(L, P[P_EMBT]);
                const float ye = fmaxf(0.2126f * el.x + 0.7152f * el.y + 0.0722f * el.z, 1e-6f);
                yl += P[P_EMBL] / fmaxf(P[P_LIGHT], 1e-6f) * B.w * ye * __powf(ye, P[P_EMBX]) * P[P_EMBG] * phi[3].x;
            }
            yl *= xa.z;
            const float u = yl * xc.z;
            for (int j = 0; j < 8; ++j) {
                const float v = a * yl * (expf(lstep * j) + u) / (1.f + u);
                wsum[j] = sqrtf(v); wmax[j] = fmaxf(v, 0.f);
            }
            wcnt = 1.f;
        }
    }
    // (a warp is a row of the block: its 32 threads add up between themselves, and the first hands it on)
    for (int o = 16; o > 0; o >>= 1) {
        for (int j = 0; j < 8; ++j) {
            wsum[j] += __shfl_down_sync(0xffffffffu, wsum[j], o);
            wmax[j] = fmaxf(wmax[j], __shfl_down_sync(0xffffffffu, wmax[j], o));
        }
        wcnt += __shfl_down_sync(0xffffffffu, wcnt, o);
    }
    if (threadIdx.x == 0 && wcnt > 0.5f) {
        for (int j = 0; j < 8; ++j) { atomicAdd(&ssum[j], wsum[j]); atomicMax(&smax[j], __float_as_int(wmax[j])); }
        atomicAdd(&scnt, wcnt);
    }
    __syncthreads();
    if (tid == 0) {
        const float4 was = phi[8];
        float ll = was.w > 0.5f ? was.x : logf(fminf(fmaxf(xa.y, 1.f), xc.w));
        if (scnt > 0.5f && __int_as_float(smax[7]) > 1e-9f) {     // (no flame's light on anything: it holds)
            float lt = lmax, lh = lmax, r0 = 0.f, h0 = 0.f;
            bool ft = false, fh = false;
            const float m1 = ssum[0] / scnt;                    // (the typical as the fire lights it: the target follows it in part)
            const float tt = xc.x * powf(fmaxf(m1 * m1, 1e-12f) / xc.x, 1.f - xa.w);
            for (int j = 0; j < 8; ++j) {
                const float m = ssum[j] / scnt, r = m * m, hb = __int_as_float(smax[j]);
                if (!ft && r >= tt) { ft = true; lt = j == 0 || r0 <= 0.f ? lstep * j : lstep * (j - 1 + logf(tt / r0) / logf(r / r0)); }
                if (!fh && hb >= xc.y) { fh = true; lh = j == 0 || h0 <= 0.f ? lstep * j : lstep * (j - 1 + logf(xc.y / h0) / logf(hb / h0)); }
                r0 = r; h0 = hb;
            }
            const float a = was.w > 0.5f ? 1.f - __powf(1.f - P[P_LEASE], xa.x) : 0.f;
            ll += a * (fminf(lt, lh) - ll);
        }
        phi[8] = make_float4(ll, expf(ll), xc.z * xa.z / fmaxf(P[P_LIGHT], 1e-6f), 1.f);
    }
}
// the colour the embers light the room by (lf_comp's el): the same for every pixel, so worked out here, once
extern "C" __global__
void lf_el(const float* __restrict__ L, const float* __restrict__ P, float4* __restrict__ phi)
{
    float3 el = lut(L, P[P_EMBT]);
    {
        const float yl = __powf(fmaxf(0.2126f * el.x + 0.7152f * el.y + 0.0722f * el.z, 1e-6f), P[P_EMBX]);
        el.x *= yl; el.y *= yl; el.z *= yl;
    }
    phi[11] = make_float4(el.x, el.y, el.z, 1.f);
}
extern "C" __global__
void lf_comp(const h4* __restrict__ g0, const h4* __restrict__ g1, const h4* __restrict__ g2,
             const h4* __restrict__ E, const float4* __restrict__ b0, const float4* __restrict__ b1,
             const float4* __restrict__ phi, const float* __restrict__ L, uchar4* __restrict__ out,
             const int W, const int H, const int w0, const int h0, const int w1, const int h1,
             const float* __restrict__ P, const float2* __restrict__ M, const h4* __restrict__ g3,
             const h4* __restrict__ g4, const float4* __restrict__ FA, const float4* __restrict__ FB,
             const float4* __restrict__ bed, const unsigned char* __restrict__ dil,
             const unsigned char* __restrict__ smd, const h4* __restrict__ g5, const h4* __restrict__ gic,
             const uint2* __restrict__ g6, const float* __restrict__ CP, uchar4* __restrict__ more, const float top)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float X = (x + 0.5f) / W, Y = (y + 0.5f) / H;
    // heat haze: what is behind the plume shifts with the gradient of the heat in front of it
    const float hz = P[P_HAZE];
    float4 A = ld4(g0[y * W + x]), B = ld4(g1[y * W + x]), B2 = ld4(g5[y * W + x]);
    const float4 gv = ld4(g2[y * W + x]);
    int kx = x, ky = y;                                          // where the surface's own record is read
    float dk = 1.f;                                              // (the detail layer's: less where the haze moves the picture)
    if (hz > 0.f) {
        const float e = 1.2f;
        const float gx = bil4(b1, X * w1 + e, Y * h1, w1, h1).w - bil4(b1, X * w1 - e, Y * h1, w1, h1).w;
        const float gy = bil4(b1, X * w1, Y * h1 + e, w1, h1).w - bil4(b1, X * w1, Y * h1 - e, w1, h1).w;
        float ox = hz * gx * H, oy = hz * gy * H;
        const float om = ox * ox + oy * oy;
        if (om > 4.f) { const float k = 2.f * rsqrtf(om); ox *= k; oy *= k; }
        if (om > 4e-4f) {
            dk = smooth(1.f, 0.09f, om);
            A = bil4(g0, x + 0.5f + ox, y + 0.5f + oy, W, H);
            B = bil4(g1, x + 0.5f + ox, y + 0.5f + oy, W, H);
            B2 = bil4(g5, x + 0.5f + ox, y + 0.5f + oy, W, H);
            kx = min(max((int)(x + 0.5f + ox), 0), W - 1); ky = min(max((int)(y + 0.5f + oy), 0), H - 1);
        }
    }
    float Vv = 1.f, sky = 1.f; float3 spec = make_float3(0.f, 0.f, 0.f), Gi = spec;
    const bool srf = phi[LV_PAR + 1].w > 0.5f && ld4(g3[ky * W + kx]).x < 0.5f;
    if (phi[LV_PAR + 1].w > 0.5f) {   // live shadows: what shows of the flames from here now (lf_lv1) x the flames' own light
        const int ws = (W + LSC - 1) / LSC, hs = (H + LSC - 1) / LSC;
        const float fx = fminf(fmaxf((kx - LSC / 2) * (1.f / LSC), 0.f), ws - 1.001f), fy = fminf(fmaxf((ky - LSC / 2) * (1.f / LSC), 0.f), hs - 1.001f);
        const int lx = (int)fx, ly = (int)fy;
        const float tx = fx - lx, ty = fy - ly;
        const h4* mh = (const h4*)(phi + LV_MAP) + (ly * ws + lx);
        const float4 a00 = ld4(mh[0]), a10 = ld4(mh[1]), a01 = ld4(mh[ws]), a11 = ld4(mh[ws + 1]);
        // (the cells at the pixel's own depth: the others are of something else, in front or behind; and those
        // that were worked out, .w: one with no light of the flames to speak of was not, and says nothing)
        const float w00 = (1.f - tx) * (1.f - ty) * (fabsf(a00.y - gv.x) < 0.03f ? 1.f : 0.02f) * (0.02f + 0.98f * a00.w);
        const float w10 = tx * (1.f - ty) * (fabsf(a10.y - gv.x) < 0.03f ? 1.f : 0.02f) * (0.02f + 0.98f * a10.w);
        const float w01 = (1.f - tx) * ty * (fabsf(a01.y - gv.x) < 0.03f ? 1.f : 0.02f) * (0.02f + 0.98f * a01.w);
        const float w11 = tx * ty * (fabsf(a11.y - gv.x) < 0.03f ? 1.f : 0.02f) * (0.02f + 0.98f * a11.w);
        Vv = (w00 * a00.x + w10 * a10.x + w01 * a01.x + w11 * a11.x) / fmaxf(w00 + w10 + w01 + w11, 1e-6f);
        if (srf) {
            const h4* gh = gic + (ly * ws + lx);
            const float4 b00 = ld4(gh[0]), b10 = ld4(gh[1]), b01 = ld4(gh[ws]), b11 = ld4(gh[ws + 1]);
            const float iw = 1.f / fmaxf(w00 + w10 + w01 + w11, 1e-6f);
            Gi = make_float3(iw * (w00 * b00.x + w10 * b10.x + w01 * b01.x + w11 * b11.x), iw * (w00 * b00.y + w10 * b10.y + w01 * b01.y + w11 * b11.y),
                             iw * (w00 * b00.z + w10 * b10.z + w01 * b01.z + w11 * b11.z));
            sky = iw * (w00 * b00.w + w10 * b10.w + w01 * b01.w + w11 * b11.w);
        }
        B.x *= Vv; B.y *= Vv; B.z *= Vv; B2.x *= Vv; B2.y *= Vv; B2.z *= Vv; B2.w *= Vv;
    }
    const float4 p0 = phi[4], p1 = phi[5], p2 = phi[6];        // (all the flames' light, shared among the NCH places)
    const float4 p3 = phi[12], p4 = phi[13], p5 = phi[14], p6 = phi[15];
    const float lg = P[P_LIGHT];
    float3 lit = make_float3(lg * (B.x * p0.x + B.y * p1.x + B.z * p2.x + B2.x * p3.x + B2.y * p4.x + B2.z * p5.x + B2.w * p6.x) + P[P_AMB],
                             lg * (B.x * p0.y + B.y * p1.y + B.z * p2.y + B2.x * p3.y + B2.y * p4.y + B2.z * p5.y + B2.w * p6.y) + P[P_AMB],
                             lg * (B.x * p0.z + B.y * p1.z + B.z * p2.z + B2.x * p3.z + B2.y * p4.z + B2.z * p5.z + B2.w * p6.z) + P[P_AMB]);
    if (srf) {
        // What is built, and the floor: each source of the flames' light by where it is this moment and how the surface
        // faces it, matt and polished, so a joint, a carving, a rough face is lit from where the flames are, and moves
        // as they do; then what comes back to it off the rest of the place.
        const uint2 q6 = g6[ky * W + kx];
        const float3 n = un6n(q6);
        const float z6 = un6z(q6), t = CP[2] - z6, u = (X * 2.f - 1.f) * CP[3] * CP[4], v = (1.f - Y * 2.f) * CP[3] + CP[5];
        const float3 p = make_float3(CP[0] + u * t, CP[1] + v * t, z6);
        const float rg = (q6.x >> 24) * (1.f / 255.f), g8 = ((q6.y >> 16) & 255u) * (1.f / 255.f), F0 = g8 * g8, jf = (q6.y >> 24) * (1.f / 255.f);
        const float il = rsqrtf(u * u + v * v + 1.f);
        const float3 vd = make_float3(-u * il, -v * il, il);
        const float nv = fmaxf(n.x * vd.x + n.y * vd.y + n.z * vd.z, 0.05f);
        const float al = rg * rg, ksp = F0 > 0.f ? smooth(0.16f, 0.34f, rg) : 0.f, kg = 0.5f * al;
        const int ns = min((int)phi[LV_PAR + 1].x * (int)phi[LV_PAR + 1].y, LSK);
        float3 D = make_float3(0.f, 0.f, 0.f);
        for (int k = 0; k < ns; ++k) {
            const float4 L = phi[LV_SRC + 3 * k], w = phi[LV_W + k];
            const float3 dl = make_float3(L.x - p.x, L.y - p.y, L.z - p.z);
            const float r2 = dl.x * dl.x + dl.y * dl.y + dl.z * dl.z, ir = rsqrtf(r2 + 1e-9f), Rl = 2.56f * L.w * L.w, id = 0.0625f / (r2 + Rl);
            const float sn = fminf(L.w * ir, 0.6f), cs = (n.x * dl.x + n.y * dl.y + n.z * dl.z) * ir, cw = fmaxf((cs + sn) / (1.f + sn), 0.f), in = Rl / (r2 + Rl);
            const float e = (cw * (1.f - in * in) + 0.5f * in * in) * id;
            D.x += w.x * e; D.y += w.y * e; D.z += w.z * e;
            if (ksp > 0.f && cs > 0.f) {                         // (GGX; the flame's width widens it, and dims it as much)
                const float3 h0 = make_float3(dl.x * ir + vd.x, dl.y * ir + vd.y, dl.z * ir + vd.z);
                const float ih = rsqrtf(h0.x * h0.x + h0.y * h0.y + h0.z * h0.z);
                const float nh = (n.x * h0.x + n.y * h0.y + n.z * h0.z) * ih, a1 = fminf(al + 0.5f * sn, 1.f), a2 = al * a1;
                const float dn = nh * nh * (a1 * a1 - 1.f) + 1.f;
                const float sp = a2 / (dn * dn) * 0.25f / ((cs * (1.f - kg) + kg) * (nv * (1.f - kg) + kg)) * cs * id;
                spec.x += w.x * sp; spec.y += w.y * sp; spec.z += w.z * sp;
            }
        }
        const float lk = ld4(g3[ky * W + kx]).x > -0.5f ? phi[LV_PAR + 5].w : 1.f, f = lg * lk * Vv * jf;
        const float gj = lg * (0.4f + 0.6f * jf);
        lit = make_float3(f * D.x + gj * Gi.x + P[P_AMB], f * D.y + gj * Gi.y + P[P_AMB], f * D.z + gj * Gi.z + P[P_AMB]);
        const float fs = f * ksp * (F0 + (1.f - F0) * 0.05f);
        spec.x *= fs; spec.y *= fs; spec.z *= fs;
    }
    // The wood as the fuel has it now: bark blackens as it chars, the char cracks into blocks, glows in the
    // cracks while the wood under it still gives off gas, glows on its faces where the char itself is burning
    // (by its own heat: more where the air reaches it), and greys over with ash; the bed likewise.
    const float fire = fminf((p0.x + p1.x + p2.x) * 0.25f, 1.5f);
    const float4 K3 = ld4(g3[ky * W + kx]), K4 = ld4(g4[ky * W + kx]);
    float emb = 0.f, Tem = P[P_EMBT];
    // The detail layer (lf_fin2): what of this pixel is the surround as it was built.  Not a log; of the hearth
    // floor, what char and ash from the fire have not covered, and no lump of the bed.
    const float3 A0 = make_float3(A.x, A.y, A.z);
    float ok = K3.x >= 0.5f ? 0.f : A.w * dk;
    if (K3.x >= 0.5f) {
        const int j = min((int)K3.x - 1, MAX_LOGS - 1);
        const bool cap = K3.x - floorf(K3.x) > 0.25f;
        const float4 sa = fsamp(FA, j, K3.y, K3.z), sb = fsamp(FB, j, K3.y, K3.z);
        const float gone = smooth(0.12f, 0.02f, sa.y) * smooth(0.05f, 0.01f, sa.z);     // no wood, no char: ash
        const float scorch = fmaxf(fmaxf(smooth(0.f, 0.035f, sa.z), cap ? K4.z : 0.f), gone);
        const float crk = smooth(0.03f, 0.14f, sa.z);
        // a fissure opens as the char deepens: a hair at first, its full width (pile_sample's) in deep char
        const float wide = LK_W0 + (1.f - LK_W0) * smooth(0.05f, LK_W1, sa.z);
        const float fis = cap ? K4.x : fminf(fmaxf((K4.x - (1.f - wide)) / wide, 0.f), 1.f);
        const float sh = (cap ? 0.03f * (0.5f + 0.8f * K4.y) * (1.f - 0.7f * K4.x)
                              : 0.024f * (0.45f + 0.9f * K4.y) * (1.f - 0.94f * smooth(0.f, 0.6f, fis) * crk)) * K3.w;
        const float k1 = A.w * scorch;
        A.x += (sh - A.x) * k1; A.y += (0.88f * sh - A.y) * k1; A.z += (0.84f * sh - A.z) * k1;
        const float ashm = fminf((cap ? 0.3f : K4.z) * smooth(0.04f, 0.6f, sb.z) + gone, 1.f);
        const float k2 = A.w * 0.8f * ashm * (0.6f + 0.4f * K4.y), av = 0.40f * K3.w;
        A.x += (av - A.x) * k2; A.y += (0.95f * av - A.y) * k2; A.z += (0.875f * av - A.z) * k2;
        // char glows by its own heat (the ramp makes 1000 K dull and 1300 K bright): its faces where ash has not
        // greyed them, and its cracks, which look into the hotter wood under it
        const float hot = smooth(0.2f, 0.42f, sa.x);
        // (block by block: one glows, the next is dark)
        const float e_face = scorch * smooth(0.3f, 0.46f, sa.x) * (1.f - 0.9f * ashm) * (0.3f + 0.7f * K4.w) * (1.f + 0.8f * smooth(0.3f, 0.95f, fis))
                           * (0.55f + 0.45f * fminf(2.f * sb.y, 1.f)) * (cap ? 1.f : 0.25f + 0.75f * smooth(0.3f, 0.7f, K4.y));
        // ... the fissures only in their depths, and only where the wood under is at a red heat: not a bright line
        // round every block (owner, 21 Dec: "giraffe skin").  Elsewhere a fissure is a black groove.
        const float deep = smooth(0.3f, 0.95f, fis) * crk;
        const float zone = smooth(LK_Z0, LK_Z1, sa.x + 0.2f * (K4.w - 0.5f)) * (cap ? 1.f : smooth(0.25f, 0.7f, K4.w + 0.5f * fminf(sb.y, 1.f) + smooth(LK_Z2, LK_Z3, sa.x)));
        const float e_crk = deep * deep * zone * (cap ? 1.f : smooth(LK_W0, 0.75f, wide)) * (0.35f + 0.65f * fminf(sb.x + sb.y, 1.f));
        // (embers breathe: the air on them is never still)
        const float br = 0.8f + 0.4f * vnoise(K3.y * 9.f + 0.37f * P[P_TIME] + 5.f * j, K3.z * 11.f - 0.21f * P[P_TIME], 977u);
        emb = A.w * fminf((e_face + e_crk) * br, 1.f);
        Tem = fminf(fmaxf(0.50f + 0.16f * smooth(0.3f, 0.9f, sa.x) + 0.10f * (K4.w - 0.5f) + LK_ZT * deep + 0.03f * fire, 0.40f), 0.72f);
    } else if (K3.x < -0.5f) {
        const float4 bs = bsamp(bed, K3.y, K3.z);
        const bool isc = K4.z > 1.5f;                              // a lump (its own face: pile_sample), or the floor's crumbs
        const float lump = isc ? 0.f : K4.z * smooth(0.03f, 0.35f, bs.y);
        const float k1 = A.w * lump * (K4.y > 0.38f ? 0.9f : 0.3f), sh = 0.03f * (0.5f + K4.y) * K3.w;
        A.x += (sh - A.x) * k1; A.y += (0.9f * sh - A.y) * k1; A.z += (0.83f * sh - A.z) * k1;
        const float k2 = A.w * (isc ? 0.2f : 0.55f) * smooth(0.25f, 0.95f, bs.z) * (1.f - 0.7f * lump), av = 0.32f * K3.w;
        A.x += (av - A.x) * k2; A.y += (0.95f * av - A.y) * k2; A.z += (0.88f * av - A.z) * k2;
        ok = isc ? 0.f : fmaxf(A.w - k1, 0.f) * (1.f - k2) * dk;
        // (its light is from between and under the lumps: K4.x, K4.w are by how shut in the spot is; it breathes)
        const float br = 0.8f + 0.4f * vnoise(K3.y * 31.f + 0.41f * P[P_TIME], K3.z * 31.f - 0.27f * P[P_TIME], 978u);
        emb = A.w * fminf(K4.x * br, 1.f) * smooth(0.3f, 0.46f, bs.x + 0.3f * (K4.y - 0.7f)) * (0.5f + 0.5f * fminf(1.6f * bs.w, 1.f)) * smooth(0.02f, 0.2f, bs.y);
        Tem = fminf(fmaxf(LK_T0 + LK_T1 * K4.w * K4.w + 0.06f * smooth(0.3f, 0.9f, bs.x) + 0.03f * fire, 0.40f), 0.84f);
    }
    // (Embers are solid and glow by their own heat alone, so they keep the steep brightness-for-temperature of
    // a glowing body: the flames' table is flattened for soot seen against the dark (LUT_GAMMA), and read as it
    // stands a dull ember comes out as bright as a flame.  Y^EMBX takes the table back to the 0.62 they were set at.)
    float3 ec = make_float3(0.f, 0.f, 0.f);
    const float3 el = make_float3(phi[11].x, phi[11].y, phi[11].z);
    if (emb > 0.f) {                                            // (it is multiplied by emb: nought where no ember shows)
        ec = lut(L, Tem);
        const float ye = __powf(fmaxf(0.2126f * ec.x + 0.7152f * ec.y + 0.0722f * ec.z, 1e-6f), P[P_EMBX]);
        ec.x *= ye; ec.y *= ye; ec.z *= ye;
    }
    const float eg = P[P_EMBG], egl = eg * phi[3].x;            // (the fuel's glow, eased: lf_chain)
    if (srf) {
        const float q0 = p0.x + p3.x, q1 = p1.x + p4.x, q2 = p2.x + p5.x, iq = 3.f / fmaxf(q0 + q1 + q2, 1e-9f);
        B.w = B2.x * (0.35f + 0.65f * fminf(q0 * iq, 2.2f)) + B2.y * (0.35f + 0.65f * fminf(q1 * iq, 2.2f)) + B2.z * (0.35f + 0.65f * fminf(q2 * iq, 2.2f));
    }
    lit.x += P[P_EMBL] * B.w * el.x * egl; lit.y += P[P_EMBL] * B.w * el.y * egl; lit.z += P[P_EMBL] * B.w * el.z * egl;
    float spl = 1.f;
    {   // (the lift: dim light on things comes up L times, bright light hardly at all; L and the knee: lf_meter)
        // (only the fire's light: the room's own, P_AMB, is as it was, so the lifted light still falls off from the fire)
        const float4 xp = phi[8];
        const float fx = lit.x - P[P_AMB], fy = lit.y - P[P_AMB], fz = lit.z - P[P_AMB];
        const float yl = (0.2126f * fx + 0.7152f * fy + 0.0722f * fz) * xp.z;
        const float sl = (xp.y - 1.f) / (1.f + yl);              // (= (L + y) / (1 + y) - 1; nothing at all at L = 1, to the bit)
        lit.x += fx * sl; lit.y += fy * sl; lit.z += fz * sl; spl = 1.f + sl;
    }
    if (P[P_HTOE] > 0.f) {                                       // (the brick hearth: the toe, HEARTH_TOE)
        const float fx = lit.x - P[P_AMB], fy = lit.y - P[P_AMB], fz = lit.z - P[P_AMB];
        const float yl = fmaxf(0.2126f * fx + 0.7152f * fy + 0.0722f * fz, 0.f), k = yl / (yl + P[P_HTOE]);
        lit.x = P[P_AMB] + fx * k; lit.y = P[P_AMB] + fy * k; lit.z = P[P_AMB] + fz * k;
    }
    float3 col = make_float3(A.x * lit.x + emb * ec.x * eg, A.y * lit.y + emb * ec.y * eg, A.z * lit.z + emb * ec.z * eg);
    float own = ok * (0.2126f * A0.x * lit.x + 0.7152f * A0.y * lit.y + 0.0722f * A0.z * lit.z);     // (its own light, of col)
    // ---- the surround (begin): what is built round the fire (not wood, not the bed) has the room's own dim, cool
    // light on it besides the fire's, and its polish gives the flames back: iron, glaze, marble, a trodden tile
    // (its record in g3, g4 says where on the screen they are seen in it, how much, how blurred: the pre-pass's
    // room hook).  The flames' picture is the glow chain's own (b0 sharp, b1 pooled), so the shine moves as they do.
    if (K3.x > -0.5f && K3.x < 0.5f) {
        const bool lamps = K4.z < 0.f;                           // (a room's lamps: warm; else the night's: cool)
        const float rm = P[P_AMB] * fabsf(K4.z) * (srf && !lamps ? fminf(2.2f * sky, 1.f) : 1.f);
        const float3 rc = lamps ? make_float3(1.28f, 0.96f, 0.60f) : make_float3(0.82f, 0.94f, 1.22f);
        col.x += A.x * rm * rc.x; col.y += A.y * rm * rc.y; col.z += A.z * rm * rc.z;
        own += ok * rm * (0.2126f * rc.x * A.x + 0.7152f * rc.y * A.y + 0.0722f * rc.z * A.z);
        {   // (the flames' light off its polish; a metal's in its own colour; lifted as the rest is)
            const float al = fmaxf((A.x + A.y + A.z) * (1.f / 3.f), 1e-4f), mt = K4.w, ls = A.w * spl;
            col.x += ls * spec.x * (1.f - mt + mt * A.x / al); col.y += ls * spec.y * (1.f - mt + mt * A.y / al); col.z += ls * spec.z * (1.f - mt + mt * A.z / al);
        }
        if (K4.x > 1e-4f) {
            const float4 ra = bil4(b0, K3.y * w0, K3.z * h0, w0, h0), rb = bil4(b1, K3.y * w1, K3.z * h1, w1, h1);
            const float ka = A.w * K4.x * (1.f - K4.y), kb = A.w * K4.x * K4.y * 0.4f;
            const float al = fmaxf((A.x + A.y + A.z) * (1.f / 3.f), 1e-4f), mt = K4.w;
            col.x += (ka * ra.x + kb * rb.x) * (1.f - mt + mt * A.x / al);
            col.y += (ka * ra.y + kb * rb.y) * (1.f - mt + mt * A.y / al);
            col.z += (ka * ra.z + kb * rb.z) * (1.f - mt + mt * A.z / al);
        }
    }
    // ---- the surround (end)
    // the flames: each slice where it falls on the screen, hidden by whatever is nearer than it
    #pragma unroll
    for (int l = 0; l < NL; ++l) {
        const float ex = P[P_AX0 + l] * X + P[P_BX0 + l], ey = P[P_AY0 + l] * Y + P[P_BY0 + l];
        if (ex <= 0.f || ex >= (float)EW || ey <= 0.f || ey >= (float)EH) continue;
        const float vis = slice_vis(gv, zl_of(l)) * smooth(0.f, P[P_EDGE] * EW, fminf(ex, EW - ex))
                        * smooth(0.f, 0.05f * EH, ey)
                        * smooth(0.f, 0.022f / DOMH * EH, EH - ey);          // (thinning out to the ground, not cut off at it)
        if (vis <= 0.f) continue;
        // (no emission is read where nothing glows in the blocks the read would take: it is nought there)
        float4 e = make_float4(0.f, 0.f, 0.f, 0.f);
        if (dil[((l * EH + (int)fminf(fmaxf(ey - 0.5f, 0.f), EH - 1.001f)) >> 3) * (EW >> 5)
                + ((int)fminf(fmaxf(ex - 0.5f, 0.f), EW - 1.001f) >> 5)])
            e = bil4(E + l * EH * EW, ex, ey, EW, EH);
        // ---- smoke (begin): this slice's veil over everything behind it, back slice first.  It gives no light
        // of its own: soot takes light out (a little more of the blue, so thin it browns what is behind), and
        // droplets send on the light that falls on them - the firelight pooled round this point (the glow
        // chain's wide level) and the room's cool light.  Thin, they scatter blue; thick, yellow-grey.
        float2 m = make_float2(0.f, 0.f);
        if (smd[((l * GH + (int)fminf(fmaxf(ey * 0.5f - 0.5f, 0.f), GH - 1.001f)) >> 3) * (GW >> 5)
                + ((int)fminf(fmaxf(ex * 0.5f - 0.5f, 0.f), GW - 1.001f) >> 5)])
            m = mbil(M, l, ex * 0.5f, ey * 0.5f);
        if (m.x + m.y > 2e-4f) {
            const float td = SLW * P[P_SMKTAU] * m.x, tp = SLW * 0.8f * P[P_SMKTAU] * m.y;
            const float trx = __expf(-(0.85f * td + 0.80f * tp)), tryy = __expf(-(td + tp)),
                        trz = __expf(-(1.20f * td + 1.30f * tp));
            const float ap = 1.f - __expf(-tp), ad = 0.38f * (1.f - __expf(-td));   // wood soot is grey, not black
            const float thick = smooth(0.15f, 1.5f, tp);
            const float4 pool = bil4(b1, X * w1, Y * h1, w1, h1);
            // (the pool is the glow's reach; further up the fire still lights it from below, by inverse square
            // from the three places the scene's own light is taken at)
            float fx_ = 0.f, fy_ = 0.f, fz_ = 0.f;
            #pragma unroll
            for (int c = 0; c < 3; ++c) {
                const float dx = (X - P[P_CU0 + 2 * c]) * P[P_SMKVH] * W / H, dy = (Y - P[P_CV0 + 2 * c]) * P[P_SMKVH];
                const float k = 0.5f / (1.f + (dx * dx + dy * dy) * P[P_SMKLR]);     // (1 / (0.14 m x the fire's scale)^2)
                const float4 f = c == 0 ? p0 : (c == 1 ? p1 : p2);
                fx_ += k * f.x; fy_ += k * f.y; fz_ += k * f.z;
            }
            // (light scattered many times in the smoke loses some of its colour: a fifth of it goes to grey)
            float qx = pool.x + fx_, qy = pool.y + fy_, qz = pool.z + fz_;
            const float ql = 0.20f * (0.30f * qx + 0.59f * qy + 0.11f * qz);
            qx = 0.80f * qx + ql; qy = 0.80f * qy + ql; qz = 0.80f * qz + ql;
            const float kl = P[P_SMKLIT], ka = P[P_SMKAMB];
            const float lx = kl * qx + 0.60f * ka, ly = kl * qy + 0.72f * ka, lz = kl * qz + 0.92f * ka;
            const float sx = (ap * (0.74f + 0.26f * thick) + ad) * lx, sy = (ap * (0.86f + 0.10f * thick) + 0.92f * ad) * ly,
                        sz = (ap * (1.12f - 0.28f * thick) + 0.80f * ad) * lz;
            col.x = col.x * (1.f - vis * (1.f - trx)) + vis * sx;
            col.y = col.y * (1.f - vis * (1.f - tryy)) + vis * sy;
            col.z = col.z * (1.f - vis * (1.f - trz)) + vis * sz;
            own *= 1.f - vis * (1.f - tryy);
        }
        // ---- smoke (end)
        col.x += SLW * vis * e.x; col.y += SLW * vis * e.y; col.z += SLW * vis * e.z;
    }
    {
        const float4 a = bil4(b0, X * w0, Y * h0, w0, h0), b = bil4(b1, X * w1, Y * h1, w1, h1);
        const float k = P[P_BLOOM];
        col.x += k * (a.x + b.x); col.y += k * (a.y + b.y); col.z += k * (a.z + b.z);
    }
    // Exposure, then the display transform.  A flame's colour lies on the very edge of what a screen can show
    // (soot at 900-1300 K has no blue at all in sRGB), so how its bright parts are brought inside decides how it
    // looks.  A shoulder on each channel alone clips them one after another: red, then green, and the cores pile
    // up at pure yellow (owner, 21 Dec: "it looks like we're just clipping the colour gamut").  A shoulder that
    // keeps the hue leaves them a flat saturated orange.  This is AgX's way (Sobotka; Blender 4's default, made for
    // fire and neon): go to an INSET set of primaries (each channel takes a share of the other two), roll each
    // channel off there, and come back.  Blue then rises with the light before green has run out, so a flame runs
    // orange, gold, cream, white without ever touching the screen's yellow corner; anything below the knee comes
    // back exactly as it went in.
    // (the surround's share of the pixel's light, for the last step; 255 where there is no detail layer: as it was)
    const float shr = phi[7].x > 0.5f
        ? 255.f * fminf(fmaxf(own, 0.f) / fmaxf(0.2126f * col.x + 0.7152f * col.y + 0.0722f * col.z, 1e-9f), 1.f) + 0.5f : 255.f;
    const float ex_ = P[P_EXPO];
    col.x = fmaxf(col.x, 0.f) * ex_; col.y = fmaxf(col.y, 0.f) * ex_; col.z = fmaxf(col.z, 0.f) * ex_;
    const float go = P[P_GAINOUT];
    float3 hot = f3(0.f, 0.f, 0.f);
    if (more) {                                                  // the picture an HDR screen gets (own_hdr.py): its flames keep more of their colour
        const float a = P[P_INSET], sp = P[P_SHP], k = 1.f - 3.f * a, s1 = a * (col.x + col.y + col.z);
        const float r = shoulder_to(k * col.x + s1, sp, top), g = shoulder_to(k * col.y + s1, sp, top), b = shoulder_to(k * col.z + s1, sp, top);
        const float s2 = a * (r + g + b), ik = 1.f / k;
        hot = f3(fminf(fmaxf((r - s2) * ik, 0.f) * go, top), fminf(fmaxf((g - s2) * ik, 0.f) * go, top), fminf(fmaxf((b - s2) * ik, 0.f) * go, top));
    }
    {
        const float a = P[P_INSET], sp = P[P_SHP], k = 1.f - 3.f * a, s1 = a * (col.x + col.y + col.z);
        const float r = shoulder(k * col.x + s1, sp), g = shoulder(k * col.y + s1, sp), b = shoulder(k * col.z + s1, sp);
        const float s2 = a * (r + g + b), ik = 1.f / k;
        col.x = fmaxf((r - s2) * ik, 0.f); col.y = fmaxf((g - s2) * ik, 0.f); col.z = fmaxf((b - s2) * ik, 0.f);
    }
    col.x = fminf(col.x * go, 1.f); col.y = fminf(col.y * go, 1.f); col.z = fminf(col.z * go, 1.f);
    if (more) more[y * W + x] = make_uchar4(hdr_more(hot.x, col.x), hdr_more(hot.y, col.y), hdr_more(hot.z, col.z), 255);
    col.x = col.x <= 0.0031308f ? 12.92f * col.x : 1.055f * __powf(col.x, 0.41667f) - 0.055f;
    col.y = col.y <= 0.0031308f ? 12.92f * col.y : 1.055f * __powf(col.y, 0.41667f) - 0.055f;
    col.z = col.z <= 0.0031308f ? 12.92f * col.z : 1.055f * __powf(col.z, 0.41667f) - 0.055f;
    const float dth = hash1(x, y, 5u) + hash1(x, y, 9u) - 1.f;      // a fixed dither: no bands in the dark glow
    uchar4 opx = pack(make_float4(255.f * col.x + dth, 255.f * col.y + dth, 255.f * col.z + dth, 255.f));
    opx.w = (unsigned char)shr;
    out[y * W + x] = opx;
}
"""

# The fireplace (style): the pre-pass for any place but the brick hearth is a second copy of pile_sample and
# lf_gbuf (lf_gbuf_fp), made from the same source with the place's own code put in at the marks (//@fp ...).  A
# copy, so that the brick hearth's is compiled exactly as it was: the pre-pass feeds the fire (through the light
# it reads back), and a change of one bit in it becomes, in a few seconds, other flames.
_FP_HOOKS = {
    # its ironwork and stones, if it has any, may be nearer than the logs and the embers
    "//@fp pieces": r"""
    const float* FP = CP + FP_AT;
    float gloss = 0.f;
    FpX fx; fx.rough = 1.f; fx.metal = 0.f; fx.cav = 1.f;
    int piece = -1;
    float3 pn = f3(0.f, 1.f, 0.f);
    // (a chimneypiece's marble, the pieces from NIN on, stands clear of the opening in front of it: a ray that is
    // inside the opening both at the marble's face and at the wall's cannot meet any of it)
    int nb = (int)FP[FP_NBOX];
    if ((int)FP[FP_NIN] < nb) {
        const float ta = o.z - FP[FP_ZF], tb = o.z - FP[FP_Z2];
        if (fp_open(o.x + u * ta, o.y + v * ta, FP[FP_W2], FP[FP_H2], FP[FP_R2])
            && fp_open(o.x + u * tb, o.y + v * tb, FP[FP_W2], FP[FP_H2], FP[FP_R2])) nb = (int)FP[FP_NIN];
    }
    for (int b = 0; b < nb; ++b) {
        float tt; float3 nn;
        const float* Bx = FP + FP_BOX + 8 * b;
        float3 db = d;
        if ((int)Bx[7] == 4) {                                      // (a lump's outline wavers, as a log's does)
            const float k = ((int)Bx[6] == 8 ? 0.16f : 0.045f) * fminf(Bx[3], Bx[5]), q = (int)Bx[6] == 8 ? 17.f : 46.f;
            db = f3(u + k * (fbm(u * q + 5.f * b, v * q, seed + 400u) - 0.5f), v + k * (fbm(u * q, v * q + 7.f * b, seed + 401u) - 0.5f), -1.f);
        }
        {   // (the ball round it, missed by the ray: not looked at; a lump's wavers 8% wider than it is)
            const float3 oc = f3(Bx[0] - o.x, Bx[1] - o.y, Bx[2] - o.z);
            const float3 qv = sub3(oc, mul3(db, dot3(oc, db) / dot3(db, db)));
            if (dot3(qv, qv) > 1.17f * (Bx[3] * Bx[3] + Bx[4] * Bx[4] + Bx[5] * Bx[5])) continue;
        }
        if (fp_piece_hit(Bx, o, db, best.t, &tt, &nn)) {
            // (the hanging body's floor is where the bed is drawn: fp_place)
            if ((int)Bx[7] % 10 == 8 && fabsf(nn.y) > 0.9999f && fabsf(o.y + db.y * tt) < 1e-3f) continue;
            // (what of it is under the ground there is not seen: a stone half sunk, a bar lying in the ash)
            const float hx = o.x + db.x * tt, hy = o.y + db.y * tt, hz = o.z - tt;
            const float gy = FP[FP_FY] > -1e-4f || (fabsf(hx) < FP[FP_BEDW] && hz > FP[FP_BEDZ0] && hz < FP[FP_BEDZ1]) ? 0.f : FP[FP_FY];
            if (hy > gy - 1e-4f) { best.t = tt; piece = b; pn = nn; }
        }
    }
    // A stove's glass (piece shape 9, its front face at B2 + B5): seen through but for its soot, a film of specks
    // (each sample meets one or not) that thickens from the airwash's clean middle to the frame, most in the bottom
    // corners, where the air that washes it does not reach.
    for (int b = 0; b < nb; ++b) {
        const float* Bx = FP + FP_BOX + 8 * b;
        if ((int)Bx[7] % 10 != 9) continue;
        const float tg = o.z - (Bx[2] + Bx[5]);
        if (tg <= 1e-4f || tg >= best.t) continue;
        const float gx = o.x + u * tg - Bx[0], gy = o.y + v * tg - Bx[1];
        if (fabsf(gx) >= Bx[3] || fabsf(gy) >= Bx[4]) continue;
        const float ex = (Bx[3] - fabsf(gx)) / Bx[3], ey = (gy + Bx[4]) / (2.f * Bx[4]);
        const float eb = fminf(ex * 1.2f, fminf(ey, 1.f - ey) * 2.2f);
        const float cx = fmaxf(1.f - 2.f * ex, 0.f), cy = fmaxf(1.f - 3.f * ey, 0.f);
        const float soot = fminf(fmaxf(0.55f * smooth(0.22f, 0.f, eb) + smooth(0.45f, 1.2f, sqrtf(cx * cx + cy * cy))
                                       + 0.5f * (fbm(gx * 60.f, gy * 60.f, seed + 610u) - 0.5f) * smooth(0.5f, 0.f, eb), 0.f), 0.97f);
        const float sxp = u * FP[2 - FP_AT] / fmaxf(FP[FP_PXM], 1e-6f) + 8192.f, syp = v * FP[2 - FP_AT] / fmaxf(FP[FP_PXM], 1e-6f) + 8192.f;
        const float rk = floorf(4.f * (sxp - floorf(sxp))) + hash1((int)floorf(sxp), (int)floorf(syp), seed + 611u);
        if (0.25f * rk < soot) {
            best.t = tg; piece = b; pn = f3(0.f, 0.f, 1.f);
        }
    }
    if (piece >= 0) {
        const float* Bx = FP + FP_BOX + 8 * piece;
        P = add3(o, mul3(d, best.t)); n = pn;
        const bool flat = fabsf(n.y) > 0.9f;
        const float3 tb = flat ? f3(0.f, 0.f, 1.f) : f3(0.f, 1.f, 0.f), ta = flat ? f3(1.f, 0.f, 0.f) : norm3(cross3(tb, n));
        const float var = hash1((unsigned)piece, seed + 250u);
        const bool lump = (int)Bx[7] == 4;                          // (a lump's grain does not turn with its face)
        const int shape = (int)Bx[7] % 10, carve = (int)Bx[7] / 10;
        float occ = 1.f;
        if (carve > 0 && shape != 6) fp_carve(Bx, shape, carve, P, &n, &occ);      // what is carved on it
        if (shape == 0 || shape == 6) {                             // a block's arrises are eased, and catch the light
            const int ax = fabsf(pn.x) > 0.5f ? 0 : (fabsf(pn.y) > 0.5f ? 1 : 2), i1 = (ax + 1) % 3, i2 = (ax + 2) % 3;
            const float rc[3] = {P.x - Bx[0], P.y - Bx[1], P.z - Bx[2]};
            const float er = fminf(0.0035f, 0.3f * fminf(Bx[3 + i1], Bx[3 + i2]));
            const float d1 = Bx[3 + i1] - fabsf(rc[i1]), d2 = Bx[3 + i2] - fabsf(rc[i2]);
            float tv[3] = {0.f, 0.f, 0.f};
            if (d1 < er) tv[i1] = (rc[i1] > 0.f ? 1.f : -1.f) * (1.f - d1 / er);
            if (d2 < er) tv[i2] = (rc[i2] > 0.f ? 1.f : -1.f) * (1.f - d2 / er);
            n = norm3(add3(n, f3(tv[0], tv[1], tv[2])));
        }
        fx.px = P.x; fx.py = P.y; fx.pz = P.z;
        if ((int)Bx[6] == 23) fp_firewood(Bx, P, n, var, seed, &alb, &gloss, &fx);
        else if ((int)Bx[6] == 31) {
            if (flat) { alb = f3(0.8f, 0.8f, 0.8f); gloss = 0.f; fx.rough = 1.f; fx.metal = 0.f; fx.cav = 1.f; fx.rm = 31; }
            else { fp_matl(10, dot3(P, ta), dot3(P, tb), ta, tb, var, FP, seed, &alb, &n, &gloss, &fx); fx.rm = 32; }
        }
        else if ((int)Bx[6] == 18 && shape == 0 && Bx[3] > 1.5f * Bx[4])     // (a board lying along: its grain runs along it)
            fp_matl(18, dot3(P, tb) + 3.f * var, dot3(P, ta), tb, ta, var, FP, seed, &alb, &n, &gloss, &fx);
        else
        fp_matl((int)Bx[6], (lump ? P.x : dot3(P, ta)) + 3.f * var, lump ? 0.97f * P.y - 0.24f * P.z : dot3(P, tb), ta, tb, var, FP, seed, &alb, &n, &gloss, &fx);
        ao = 0.45f + 0.55f * fminf(fmaxf(pile_sdf(LG, nl, add3(P, mul3(pn, 0.03f)), -1) / 0.05f, 0.f), 1.f);
        if ((int)Bx[6] == 8) {                                      // a stone by a fire: sooted on the side that faces it
            const float3 tf = norm3(f3(-P.x, 0.25f - P.y, -P.z));
            ao *= 1.f - 0.25f * smooth(0.f, 0.8f, dot3(pn, tf)) * (0.6f + 0.4f * var);
            ao *= 0.2f + 0.8f * smooth(0.f, 0.04f, P.y - fmaxf(FP[FP_FY], 0.f));
        }
        else {                                                      // iron in the fire's reach: sooted, its polish gone
            const float3 df = f3(P.x * 0.6f, P.y - 0.12f, P.z);
            const float st = smooth(0.34f, 0.14f, sqrtf(dot3(df, df)));
            ao *= 1.f - 0.6f * st; gloss *= 1.f - st; fx.rough += (1.f - fx.rough) * st;
        }
        if (shape == 8 && (P.x - Bx[0]) * pn.x + (P.z - Bx[2]) * pn.z < 0.f) {
            // The inside of a hanging hood, the fire's own back wall: gored steel, a weld between each two plates; matt
            // black with soot up where the smoke rolls, in tongues; down behind the fire the heat has burnt it clean to
            // a brown and grey scale; ash dusts its foot.
            const float rx = P.x - Bx[0], rz = P.z - Bx[2], ph = atan2f(rx, rz), hy = P.y, q = ph * 1.9099f;
            const float bead = smooth(0.007f, 0.002f, fabsf(q - floorf(q + 0.5f)) * 0.5236f * sqrtf(rx * rx + rz * rz));
            const float tong = fbm(ph * 6.f, hy * 2.4f, seed + 740u), mot = fbm(ph * 17.f, hy * 21.f, seed + 741u), fin = fbm(ph * 85.f, hy * 95.f, seed + 742u);
            const float up = smooth(-0.04f, 0.34f, hy + 0.20f * (tong - 0.5f) + 0.05f * (fin - 0.5f));
            const float3 scale = mul3(mix3(f3(0.052f, 0.032f, 0.022f), f3(0.024f, 0.022f, 0.022f), smooth(0.36f, 0.62f, mot)), 0.6f + 0.8f * fin);
            alb = mix3(scale, mul3(f3(0.0065f, 0.0060f, 0.0060f), 0.6f + 0.8f * fin), 0.12f + 0.88f * up);
            alb = mix3(alb, f3(0.12f, 0.112f, 0.105f), 0.55f * smooth(0.055f, 0.f, hy) * smooth(0.35f, 0.7f, mot + 0.3f * fin));
            alb = mul3(alb, 1.f + 0.7f * bead);
            float gx, gy; vnoise_g(ph * 5.f, hy * 7.f, seed + 743u, &gx, &gy);
            n = norm3(add3(n, add3(mul3(ta, 0.07f * gx), mul3(tb, 0.07f * gy))));
            gloss = 0.02f * (1.f - up); fx.rough = 0.8f; fx.metal = 0.f; ao = fmaxf(ao, 0.6f);
        }
        if (FP[FP_W2] < 1e3f || FP[FP_FY] < -1e-4f) ao *= 0.55f + 0.45f * smooth(0.f, 0.09f, P.y - FP[FP_FY]);
        if (carve == 16) {
            const float so = fbm(P.x * 5.f, P.y * 5.f, seed + 420u), fl = smooth(0.52f, 0.70f, fbm(P.x * 13.f, P.y * 13.f, seed + 421u));
            const float up = smooth(0.75f, 0.10f, P.y) * smooth(0.42f, 0.05f, fabsf(P.x));          // (most where the flames lick it)
            alb = mix3(mul3(alb, 0.55f + 0.5f * so), f3(0.060f, 0.030f, 0.016f), 0.45f * fl * (1.f - 0.6f * up));
            alb = mul3(alb, 1.f - 0.55f * up);
            gloss *= 0.30f * (1.f - 0.8f * up); fx.rough = fmaxf(fx.rough, 0.80f);
        }
        alb = mul3(alb, ao * occ);
        fx.cav *= occ; jfs = fx.jf;
    } else
""",
    # what is behind everything: the place, not the brick hearth (whose code, between these two, is never reached)
    "//@fp place end": "}",
    "//@fp place": "fp_place(o, d, FP, seed, LG, nl, &P, &n, &alb, &code, &su, &sv, &ao, d4, &gloss, &fx); jfs = code == -1.f ? 1.f : fx.jf; jD = fx.jD; j1 = fx.j1; j2 = fx.j2; jax = f3(fx.jx, fx.jy, fx.jz); jnz = f3(fx.nx, fx.ny, fx.nz); if (false) {",
    # each light: the place's own shadows, and a polished surface's shine (iron, glaze, marble)
    "//@fp light": r"""
        {
            if (gloss > 0.f && k < NCH && cs > 0.f && fx.rough > 0.28f) {
                const float3 hv = norm3(add3(mul3(dl, rsqrtf(r2 + 1e-9f)), norm3(sub3(o, Ps))));
                const float al = fx.rough * fx.rough, sh = fminf(2.f / (al * al) - 2.f, 90.f);
                const float nh = dot3(n, hv);
                if (nh > fmaxf(1.f - 8.f / sh, 1e-4f))              // (elsewhere it is nothing: not worked out)
                    e += fminf(gloss * (sh + 8.f) * 0.125f * powf(nh, sh) * cs * 0.0625f / (r2 + 0.0045f)
                               / fmaxf(0.2126f * alb.x + 0.7152f * alb.y + 0.0722f * alb.z, 0.01f), 6.f);
            }
            if (e > 1e-4f && (k >= NCH || Rsh > 0.f)) {             // (Rsh < 0: the flames' shadows are worked out live, lf_lv1)
                e *= fp_soft(FP, Ps, Lp, k < NCH ? fabsf(Rsh) : LT[3 * (NCH + 4) + 1]);
                // (under a grate's bottom bars the light is the bed's underside's, which the air coming up through
                // it keeps at its hottest: an ash pit and the hearth before a fret are lit by it.  SHADOW_UNDER_GLOW)
                if (k >= NCH && FP[FP_GRIDP] > 1e-4f && Ps.y < 0.f) e *= LT[3 * (NCH + 4)];
            }
        }
""",
    # the room gives a little of the fire's light back, from in front
    "//@fp room": r"""
    float rl = 0.f;                                               // how open to the room, for what is built
    if (code == 0.f) { glo = gloss; rgo = fx.rough; }
    if (code == 0.f) {
        // What is built round the fire (not wood, not the bed) has four numbers to spare in the pre-pass, and
        // lf_comp reads them: the room's own dim light on it (d4[2]: from in front and above, soft, shadowed by
        // the place; it does not flicker), and its polish: where on the screen the flames are that it gives back
        // (su, sv: the way a mirror there looks, taken to the fire's middle), how much of them (d4[0]: more at a
        // low look, as glass does), how blurred (d4[1]: by its roughness and how far off they are), and whether
        // tinted its own colour (d4[3]: a metal).
        const float hx_ = hash1((unsigned)(u * 60000.f + 70000.f), (unsigned)(v * 60000.f + 70000.f), seed + 500u);
        const float hy_ = hash1((unsigned)(u * 60000.f + 70000.f), (unsigned)(v * 60000.f + 70000.f), seed + 501u);
        const float3 Lr[3] = {f3(-0.62f + 0.3f * (hx_ - 0.5f), 0.55f + 0.3f * (hy_ - 0.5f), 0.62f),
                              f3(0.10f + 0.4f * (hy_ - 0.5f), 0.85f, 0.55f + 0.3f * (hx_ - 0.5f)),
                              f3(0.66f + 0.3f * (hx_ - 0.5f), 0.30f + 0.3f * (hy_ - 0.5f), 0.70f)};
        const float wr[3] = {0.5f, 0.3f, 0.2f};
        const float3 Vr = norm3(sub3(o, P));
        const float al_ = fx.rough * fx.rough, shr = fminf(2.f / (al_ * al_) - 2.f, 60.f);
        const float ksp = gloss > 0.f && fx.rough > 0.28f
                        ? gloss * (shr + 8.f) * 0.125f / fmaxf(0.2126f * alb.x + 0.7152f * alb.y + 0.0722f * alb.z, 0.01f) : 0.f;
        for (int i = 0; i < 3; ++i) {
            const float3 L = norm3(Lr[i]);
            const float cl = dot3(n, L);
            float c = fmaxf((cl + 0.3f) / 1.3f, 0.f);
            if (ksp > 0.f && cl > 0.f) {
                const float nh = dot3(n, norm3(add3(L, Vr)));
                if (nh > fmaxf(1.f - 8.f / shr, 1e-4f)) c += fminf(ksp * powf(nh, shr) * cl, 4.f);
            }
            rl += wr[i] * c;
        }
        rl *= fx.cav;
        d4[2] = FP[FP_FILL] * rl * ao * (FP[FP_W2] < 1e3f ? 1.f : expf(-sqrtf(P.x * P.x + P.z * P.z) * 0.22f));
        if (FP[FP_LMP + 3] != 0.f) {                              // a room with its lamps lit: their light is warm (less than 0: lf_comp)
            d4[2] += fp_lamps(FP, P, n, Vr, gloss, 0.2126f * alb.x + 0.7152f * alb.y + 0.0722f * alb.z, fx);
            if (fx.rm == 31) d4[2] = 3.f * fabsf(FP[FP_LMP + 3]);    // (the lamp's own mouth)
            if (fx.rm == 32) { const float e = 1.f - fmaxf(dot3(n, Vr), 0.f); d4[2] += fabsf(FP[FP_LMP + 3]) * (0.06f + 0.6f * e * e * e); }   // (its body: what the wall behind gives back)
            d4[2] = -fmaxf(d4[2], 1e-4f);
        }
        if (gloss > 0.f) {
            const float3 Vv = norm3(sub3(o, P));
            const float nv = dot3(n, Vv);
            const float3 R = sub3(mul3(n, 2.f * nv), Vv);
            const float s = fabsf(R.z) > 1e-4f ? -P.z / R.z : -1.f;
            if (s > 0.02f && nv > 0.f) {
                const float hx = P.x + s * R.x, hy = P.y + s * R.y;
                const float X = ((hx - o.x) / (o.z * CP[3] * CP[4]) + 1.f) * 0.5f, Y = (1.f - ((hy - o.y) / o.z - CP[5]) / CP[3]) * 0.5f;
                const float in = smooth(0.f, 0.05f, fminf(fminf(X, 1.f - X), fminf(Y, 1.f - Y)));
                if (in > 0.f) {
                    const float k5 = 1.f - nv, fr = gloss + (1.f - gloss) * k5 * k5 * k5 * k5 * k5;
                    const float sm = (1.f - fx.rough) * (1.f - fx.rough);
                    su = X; sv = Y;
                    d4[0] = fminf(fr, 0.7f) * sm * in * fminf(ao * 1.5f, 1.f);
                    if (d4[0] > 0.004f) d4[0] *= fp_shadow(FP, Ps, f3(hx, hy, 0.f));
                    d4[1] = fminf(fx.rough * (0.5f + 2.0f * s), 1.f);
                    d4[3] = fx.metal;
                }
            }
        }
    }
    {
        // (what is built takes the room's return of the fire's light as it takes the room's own: from in front
        // and above, soft, shadowed by the place)
        // (a big room gives the light back nearest the opening it came out of: bounce_reach)
        const float rb = FP[FP_BOUNCE] * (code == 0.f ? 1.7f * rl : 0.3f + 0.7f * fmaxf(n.z, 0.f))
                       / (1.f + (P.x * P.x + (P.y - 0.3f) * (P.y - 0.3f)) * FP[FP_BREACH]);
        for (int c = 0; c < NCH; ++c) G4[c] += rb;
        // ... and the hearth in front of the fire gives it back from below: so many patches of the hearth and the
        // floor, each as bright as the three places light it (FP_VL), shining up (a matt floor's cosine) on what
        // stands before the wall, shadowed by the chimneypiece's own marble
        const int nv = (int)FP[FP_NVL];
        if (nv > 0 && P.z > FP[FP_Z2] - 0.002f && P.y > FP[FP_FY] + 0.004f) {
            for (int i = 0; i < nv; ++i) {
                const float* V = FP + FP_VL + 6 * i;
                const float3 dl = sub3(f3(V[0], V[1], V[2]), Ps);
                const float r2 = dot3(dl, dl), ir = rsqrtf(r2 + 1e-9f);
                float e = fmaxf((dot3(n, dl) * ir + 0.15f) / 1.15f, 0.f) * fmaxf(-dl.y * ir, 0.f) / (r2 + 0.02f);
                if (e > 1e-5f) {
                    const float ilv = 1.f / fmaxf(r2, 1e-12f);
                    for (int b = (int)FP[FP_NIN], nb = (int)FP[FP_NBOX]; b < nb; ++b) {
                        float tt; float3 nn;
                        {   const float* Bq = FP + FP_BOX + 8 * b;       // (the ball round it, missed: nothing cast)
                            const float3 oc = f3(Bq[0] - Ps.x, Bq[1] - Ps.y, Bq[2] - Ps.z);
                            const float3 qv = sub3(oc, mul3(dl, fminf(fmaxf(dot3(oc, dl) * ilv, 0.f), 1.f)));
                            if (dot3(qv, qv) > Bq[3] * Bq[3] + Bq[4] * Bq[4] + Bq[5] * Bq[5]) continue; }
                        if (fp_piece_hit(FP + FP_BOX + 8 * b, Ps, dl, 1.f, &tt, &nn)) { e *= 0.08f; break; }
                    }
                    G4[0] += V[3] * e; G4[3] += V[3] * e; G4[1] += V[4] * e; G4[4] += V[4] * e; G4[6] += V[4] * e;
                    G4[2] += V[5] * e; G4[5] += V[5] * e;
                }
            }
        }
    }
    {   // A fire closed in a body (a stove: its clip box, piece shape 7; a hanging fireplace: its body, 8): its flames
        // and its smoke are seen only by a ray that has gone into it.  What a ray meets outside it is taken to be in
        // front of every sheet (the depth lf_comp hides them by).
        int nclip = 0;
        bool inside = false;
        const float3 Pq = sub3(P, mul3(norm3(d), 0.01f));
        for (int b = 0, nbc = (int)FP[FP_NBOX]; b < nbc && !inside; ++b) {
            const float* Bc = FP + FP_BOX + 8 * b;
            const int sh = (int)Bc[7] % 10;
            if (sh == 7) { ++nclip; inside = fabsf(Pq.x - Bc[0]) < Bc[3] && fabsf(Pq.y - Bc[1]) < Bc[4] && fabsf(Pq.z - Bc[2]) < Bc[5]; }
            else if (sh == 8) { ++nclip; inside = hang_inside(Bc, Pq); }
        }
        if (nclip > 0 && !inside) P.z = 2.f;
    }
""",
}


def _styled_prepass(src: str) -> str:
    seg = src[src.index("//@fp copy begin"):src.index("//@fp copy end")]
    seg = seg.replace("pile_sample", "pile_sample_fp").replace("lf_gbuf", "lf_gbuf_fp")
    # (what is the brick hearth's alone is left out, and what stands for it put back: the places' copy is as it was)
    seg = re.sub(r"[ ]*//@hb begin.*?//@hb end\n", "", seg, flags=re.S).replace("//@hbx ", "")
    for mark, code in _FP_HOOKS.items():
        assert seg.count(mark) == 1, mark
        seg = seg.replace(mark, code)
    return seg


_SRC += _styled_prepass(_SRC)


def fire_box(fp: dict) -> tuple:
    """A fireplace's gas box: its width, height and left edge (m), metres per velocity cell, the sheets' depths.
    The brick hearth's is DOM_W x DOM_H; a bigger place's fire (fp["scale"]) has the same cells over more room; a
    place whose fire stands further forward (fp["zoff"]) has its sheets that much nearer; a place with a wind has
    its box moved downwind (fp["shift"], m): room for the smoke it carries off."""
    s, zo = fp["scale"], fp.get("zoff", 0.0)
    return DOM_W * s, DOM_H * s, X0 * s + fp.get("shift", 0.0), CELL * s, tuple(_zl_at(z, s, zo) for z in ZL)


def _zl_at(z: float, scale: float, zoff: float) -> float:
    return round(z * scale + zoff, 6) if zoff else z * scale


def _build_of(fp: dict) -> tuple:
    """What a fireplace's kernels are built from (_src_for's arguments)."""
    return (float(fp["scale"]), int(fp["slots"]), float(fp.get("zoff", 0.0)), bool(fp.get("open_front", False)),
            float(fp.get("shift", 0.0)))


def _src_for(scale: float, slots: int, zoff: float = 0.0, open_front: bool = False, shift: float = 0.0) -> str:
    """The kernels for a place whose fire is `scale` times the brick hearth's, with `slots` places for logs: the
    same source, its box and sheets that much bigger (every length the kernels take in metres stays in metres;
    speeds are sent in cells by _advance, from the same box).  `zoff`: its sheets that much further forward;
    `open_front`: its front sheet is the air before the front log (front_open); `shift`: its box moved that many
    m along x.  The hearth's own is _SRC itself."""
    if scale == 1.0 and slots == MAX_LOGS and not zoff and not open_front and shift == 0.0:
        return _SRC
    src = ("#define LF_OPEN_FRONT 1\n" if open_front else "") + _SRC
    if zoff:
        old = f"#define ZL_INIT {{{', '.join(f'{z}f' for z in ZL)}}}\n"
        assert src.count(old) == 1, old
        src = src.replace(old, f"#define ZL_INIT {{{', '.join(f'{_zl_at(z, 1.0, zoff)}f' for z in ZL)}}}\n")
    for old, new in (
            (f"#define MAX_LOGS {MAX_LOGS}\n", f"#define MAX_LOGS {slots}\n"),
            (f"#define DOMW {DOM_W}f\n#define DOMH {DOM_H}f\n#define DOMX0 {X0}f\n#define VMAXC {VMAX}f\n",
             f"#define DOMW {DOM_W * scale}f\n#define DOMH {DOM_H * scale}f\n#define DOMX0 {X0 * scale + shift}f\n"
             f"#define VMAXC {VMAX / scale}f\n"),
            (f"#define ZL_INIT {{{', '.join(f'{_zl_at(z, 1.0, zoff)}f' for z in ZL)}}}\n",
             f"#define ZL_INIT {{{', '.join(f'{_zl_at(z, scale, zoff)}f' for z in ZL)}}}\n"),
            # the sheets are that much further apart, so each stands for that much more of the wood's depth: the
            # band round a log its gas comes off in is as much deeper (as GAS_NL has it for more sheets, the
            # other way)
            ("if (jm >= 0 && d > 0.f && d < 0.03f) {", f"if (jm >= 0 && d > 0.f && d < {0.03 * scale}f) {{"),
            ("const float bd = d * (1.f / 0.009f), band", f"const float bd = d * (1.f / {0.009 * scale}f), band")):
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    return src

_KERNELS = ("lf_vel", "lf_rturb", "lf_conf", "lf_div", "lf_jacobi", "lf_coarse", "lf_jacobik", "lf_proj", "lf_depth", "lf_sca", "lf_scb", "lf_emit", "lf_sparks",
            "lf_pre", "lf_chain", "lf_meter", "lf_lvs", "lf_lv0", "lf_lv1", "lf_gbuf", "lf_comp", "lf_shut", "lf_smoke", "lf_smup", "lf_fuel", "lf_bed",
            "lf_fsum", "lf_src", "lf_blur", "lf_up2", "lf_el", "lf_dil", "lf_near", "lf_gbuf_r", "lf_conf_r", "lf_scb_r", "lf_bark",
            "lf_gbuf_q", "lf_fin2", "lf_fin", "lf_gi0", "lf_gi1", "lf_gi2")


_SCANS = {}                     # (GPU) -> the scans' pictures there, and the table the kernels find them by


_SCAN_OF = {26: 0, 27: 1, 0: 2, 19: 2, 2: 3, 1: 4, 6: 5, 11: 6, 7: 7, 8: 8, 29: 9, 30: 10}     # material -> scan (scan_of)


def _scans_for(fp: dict) -> list:
    """The scans a fireplace shows, by its surfaces' materials and its pieces'."""
    b = fp["block"]
    mats = {26, 27} if not fp["kind"] else {int(b[i]) for i, k in enumerate(_FP) if k[0] == "M"}
    mats |= {int(b[FP_BOX + 8 * j + 6]) for j in range(int(b[_FP.index("NBOX")]))}
    return sorted({_SCAN_OF[m] for m in mats if m in _SCAN_OF})


def _scan_table(ctx, want: list) -> np.ndarray:
    """The scanned surfaces (log_fire_scans/) in `want`, read and put on this GPU once each (45 MB: every size of it, a
    dot at the end).  Those already there stay: another fireplace may be showing them."""
    from PIL import Image
    cp, dev = ctx.cp, ctx.cp.cuda.Device().id
    tab, keep = _SCANS.setdefault(dev, (np.zeros(16, np.dtype([("A", np.uint64), ("B", np.uint64), ("f", np.float32, 6)])), []))
    want = [i for i in want if not tab[i]["A"]]
    if want:
        d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "log_fire_scans")
        meta = json.load(open(os.path.join(d, "scans.json")))

        def read(f):
            return np.asarray(Image.open(os.path.join(d, f)).convert("L" if f.endswith("_n.webp") else "RGB"))
        with ThreadPoolExecutor(4) as pool:                  # (one after another they take 6 s)
            pics = list(pool.map(read, [SCAN_USE[i][0] + e for i in want for e in ("_n.webp", ".webp")]))
        for j, i in enumerate(want):
            (key, tint, turn, big), q, c = SCAN_USE[i], pics[2 * j], pics[2 * j + 1]
            n = c.shape[0]
            L = cp.asarray(c).astype(cp.float32) / 255.0
            L = cp.where(L <= 0.04045, L / 12.92, ((L + 0.055) / 1.055) ** 2.4)
            q = cp.asarray(q).astype(cp.float32)
            A = cp.concatenate([L, q[3 * n:, :, None] / 255.0], 2)
            B = cp.stack([q[:n], q[n:2 * n], q[2 * n:3 * n], cp.zeros((n, n), cp.float32)], 2)
            B[..., 3] = q[3 * n:]                        # (the roughness with the normals: read together)
            oa, ob = [], []
            while True:
                oa.append((cp.sqrt(cp.clip(A, 0, 1)) * 255.0 + 0.5).astype(cp.uint8).reshape(-1, 4))
                ob.append(cp.clip(B + 0.5, 0, 255).astype(cp.uint8).reshape(-1, 4))
                if A.shape[0] == 1:
                    break
                m = A.shape[0] // 2
                A, B = A.reshape(m, 2, m, 2, 4).mean((1, 3)), B.reshape(m, 2, m, 2, 4).mean((1, 3))
            a, b = cp.concatenate(oa), cp.concatenate(ob)
            keep += [a, b]
            tab[i] = (a.data.ptr, b.data.ptr, (big * meta[key]["size"], big * meta[key]["relief"], *tint, turn))
    return tab


def _clamp01(x: float) -> float:
    return min(max(float(x), 0.0), 1.0)


def fire_ramp(adapt: float, gamma: float = 0.62) -> np.ndarray:
    """Temperature (0..LUT_MAX; 1 = 1700 K) -> linear sRGB, [LUT_N, 4].

    Soot's glow is Planck's law times its 1/wavelength emissivity.  The eye (and a camera's white balance)
    adapts to the fire: a von Kries scaling in CAT02 cone space takes the 1700 K white `adapt` of the way to the
    display's white (Nguyen et al. 2002, section 5.2).  Brightness is the physical luminance to the power
    `gamma`: the physical ramp spans 400:1 between 1200 K and 1700 K, more than a screen shows."""
    nm = np.linspace(380.0, 780.0, 81)

    def lobe(mu, s1, s2):
        return np.exp(-0.5 * ((nm - mu) / np.where(nm < mu, s1, s2)) ** 2)

    xb = 1.056 * lobe(599.8, 37.9, 31.0) + 0.362 * lobe(442.0, 16.0, 26.7) - 0.065 * lobe(501.1, 20.4, 26.2)
    yb = 0.821 * lobe(568.8, 46.9, 40.5) + 0.286 * lobe(530.9, 16.3, 31.1)
    zb = 1.217 * lobe(437.0, 11.8, 36.0) + 0.681 * lobe(459.0, 26.0, 13.8)
    th = np.linspace(0.0, LUT_MAX, LUT_N)
    T = 300.0 + 1400.0 * th
    lam = nm * 1e-9
    spec = 1.0 / (lam[None, :] ** 6 * (np.exp(np.minimum(1.4388e-2 / (lam[None, :] * T[:, None]), 600.0)) - 1.0))
    xyz = np.stack([(spec * xb).sum(1), (spec * yb).sum(1), (spec * zb).sum(1)], 1)
    i1 = int(round((LUT_N - 1) / LUT_MAX))
    y1 = xyz[i1, 1]
    cat = np.array([[0.7328, 0.4296, -0.1624], [-0.7036, 1.6975, 0.0061], [0.0030, 0.0136, 0.9834]])
    lms_fire = cat @ (xyz[i1] / y1)
    lms_d65 = cat @ np.array([0.95047, 1.0, 1.08883])
    scale = (lms_d65 / lms_fire) ** adapt
    m = np.linalg.inv(cat) @ np.diag(scale) @ cat
    to_rgb = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    rgb = (xyz / y1) @ (to_rgb @ m).T
    lum = np.maximum(rgb @ np.array([0.2126, 0.7152, 0.0722]), 1e-30)
    mn = rgb.min(1)
    k = np.where(mn < 0, lum / np.maximum(lum - mn, 1e-30), 1.0)          # out of gamut: towards grey, same light
    rgb = lum[:, None] + (rgb - lum[:, None]) * k[:, None]
    rgb = np.maximum(rgb, 0.0) / lum[:, None] * (lum[:, None] / lum[i1]) ** gamma
    out = np.zeros((LUT_N, 4), np.float32)
    out[:, :3] = rgb
    return out


def _unit(v):
    v = np.asarray(v, np.float64)
    return v / np.linalg.norm(v)


# ------------------------------------------------------------------ the fireplace (style): begin
# A style is a place and a fire laid in it, held as data: one entry of FIREPLACES each (owner, 21 Dec: "if we get
# the fuel physics right, then we can easily offer user a RANGE of fire types e.g. castle, bonfire, palace, cosy
# Victorian").  Nothing in an entry is about the flames: they follow from the fuel and where it lies.
# Metres; x across, y up from the plane the fire lies on (y = 0: the gas's floor and the bed of embers), z towards
# the room; the fire's middle is x = 0, z = 0.  The gas is three slices at ZL in a window DOM_W wide and DOM_H high,
# so wood burns where it lies across -0.11 < z < 0.12, within half a metre of the middle, and a pile much over
# 0.3 m high leaves the flames no room.
#   view     where it is looked at from: the camera, the height seen at z = 0, how much of that is below y = 0
#   drop     how far the hearth is below y = 0 (a grate stands off the hearth)
#   back     the fireback: z, half its width, what it is of; its soot (1 = the brick hearth's, a little over = a
#            small fire box's, black) and the soot's reach (x the brick hearth's)
#   plate    an inner plate across the fire (a register's or a canopy's opening): z, half width, height, arch
#   front    the surround: z, the opening's half width, its height above y = 0, its arch; a reveal's depth; what
#            the slips round the opening are of and how wide (band), then the jambs (surround, band2), then the wall
#   cheeks   what the sides are of: behind the plate (or the reveal), and before it
#   floor, hearth    what the hearth is of, inside and out in the room
#   grate    a basket the fire lies in (the bed of embers is its floor): half width, back, front, bars' radius and
#            heights; `grid`: its bottom bars, running back to front (pitch, width, depth); `fret`: closed below
#            by an ash-pan cover with upright slots (pitch, slot: whole mm), else it stands on corner standards;
#            `glow`: how high over the bottom bars the bed's glow is, and how wide a patch of it is
#   dogs     fire-dogs, the logs lying across their two bars: x of each, the bars' top and thickness, their run
#            back to front, the uprights' height
#   ring     a ring of stones round an open fire: its radius, how many, their size
#   chimneypiece   a carved surround standing before the wall (the front's slips and ground are its flat parts):
#            what of; each plinth block (width, height, projection); the columns (their axis' x, diameter at the
#            foot and at the top, the base's height, the whole column's, the capital's: Ionic, the shafts fluted);
#            the entablature over them (architrave, frieze, cornice: heights), how wide it breaks forward over
#            each column (half), the frieze's tablet (width, height, projection), the shelf
#   pieces   anything else, as ("box" | "lump", centre, half sizes, what of) or ("bar", axis, centre, half length, radius, what of)
#   logs     the lay: (x, +-), y, (z, +-), ("yaw", degrees, +-, pitch) or ("axis", (x, y, z)), (half length, +-),
#            radius, in the order a hand lays them (each is lowered on and left to find its rest); `mirror`: the
#            seed may lay it the other way round
#   new_log  what goes on later: its length and its radius (ranges)
#   fire     how big a fire the place holds: `scale`, the gas's room against the brick hearth's metre by 0.75 m
#            (the same cells over more room: a bigger fire costs the same); `slots`, places for logs (laid, put
#            on, and the halves of broken ones); `logs`, the lay below and its logs x this.  Not said: the brick
#            hearth's (1, MAX_LOGS, 1)
#   foot     the bed of embers' half width and half depth
#   air      what the place does to the air: (x, +) on the draught setting; the flue's draw, m/s; out of doors the
#            column's own draw (plume), the wind (m/s at the box's top at the default draught; the draught setting
#            scales it), how far the box sits downwind for the smoke it carries (shift, m), how smoky the fuel is
#            against a hearth's (smoky), and how fast smoke thins in the column and out of it (smoke_thin, thin_cool)
#   room     how much of the fire's light the room gives back (bounce); x its own dim light (light); the hearth
#            and floor in front giving the fire's light back up onto the surround (hearth_bounce: x the one
#            bounce off them as it is worked out from where they lie)
# Real sizes (looked up 21 Dec): a Victorian tiled register grate is a 38 x 38 in cast insert about 13 in deep with
# a 16 in fire, its tile panels five 6 in tiles high; Georgian marble chimneypieces have openings about 40 in wide
# by 36-40 in high, their dog grates about 25-30 in wide, 15 in deep and 16-24 in high; Gothic fire-dogs stand
# 15-29 in high and run 27 in back; a great hall's hearth is two to three metres wide.
MATS = {"brick": 0, "ashlar": 1, "firebrick": 2, "cast_iron": 3, "tile": 4, "marble": 5, "flagstone": 6, "earth": 7,
        "fieldstone": 8, "steel": 9, "brass": 10, "plaster": 11, "slate": 12, "quarry_tile": 13, "wrought_iron": 14,
        "painted_wood": 15, "siena": 16, "wallpaper": 17, "mahogany": 18, "brick_flat": 19, "oak": 20, "black_steel": 21,
        "concrete": 22, "firewood": 23, "night_glass": 24, "oak_beam": 25, "hearth_brick": 26, "soot": 28, "fluted_travertine": 29,
        "walnut_slats": 30, "brass_lamp": 31}
DEFAULT_STYLE = "hearth"
BONFIRE_SCALE, BONFIRE_SLOTS, BONFIRE_LOGS = 1.5, 12, 1.25
FIREPLACES = {
    # The brick hearth the scene was made on: an open fire on the hearth floor against a sooty brick fireback.
    "hearth": {
        "label": "Brick hearth",
        "view": {"cam": CAM, "height": VIEW_H, "floor_at": FLOOR_AT},
        "back": {"z": ZW, "of": "brick"},
        "logs": [   # two across the bottom, one over them pointing out at the viewer, one leaning in from the
                    # side, a small piece in front (the front one short and to one side: the embers show past its end)
            ((-0.02, 0.015), 0.060, (-0.110, 0.008), ("yaw", 6, 5, 0.0), (0.265, 0.02), 0.060),
            ((0.085, 0.015), 0.050, (0.108, 0.008), ("yaw", -5, 5, 0.0), (0.170, 0.015), 0.050),
            ((-0.03, 0.02), 0.164, (0.0, 0.0), ("yaw", 62, 7, 0.0), (0.20, 0.015), 0.048),
            ((-0.185, 0.01), 0.128, (-0.02, 0.0), ("axis", (0.816, 0.527, -0.238)), (0.175, 0.0), 0.044),
            ((0.215, 0.015), 0.036, (0.165, 0.01), ("yaw", -28, 8, 0.0), (0.105, 0.0), 0.036),
        ],
        "mirror": True,
        "new_log": {"length": (0.34, 0.46), "radius": (0.042, 0.054)},
        "foot": (0.32, 0.19),
        "room": {"fill": 2.0},
    },
    # A great hall's hearth: dressed stone, two metres wide and 0.9 m deep, splayed cheeks, a flagged floor, a
    # pair of wrought-iron fire-dogs.  A great back log, a middle log and a forestick across the dogs' bars, two
    # more in the valleys between them.  The bars lie in the ash, just proud of it: big logs held 4-7 cm clear of
    # the embers were tried (21 Dec) and burnt down to a quarter to a half of their first flames in half an hour,
    # where the brick hearth's pile keeps over half; the fuel model wants its logs in the embers.
    "great_hall": {
        "label": "Great hall",
        "view": {"cam": (0.0, 0.80, 3.4), "height": 1.278, "floor_at": 0.222},   # (owner, 23 Dec: zoom 0.9 as its 1; was 1.15, 0.20)
        "back": {"z": -0.50, "half_width": 0.83, "of": "ashlar", "soot": 1.0, "soot_reach": 2.3},
        "front": {"z": 0.40, "half_width": 1.0, "height": 1.5, "arch": 0.22, "of": "ashlar", "band": 0.5, "wall": "ashlar"},
        "cheeks": ("ashlar", "ashlar"),
        "floor": "flagstone", "hearth": "flagstone",
        "pieces": [("box", (0.0, 0.40, -0.488), (0.44, 0.40, 0.012), "cast_iron", {"carve": 16})],
        "dogs": {"x": 0.27, "top": 0.12, "bar": 0.034, "back": -0.47, "front": 0.26, "upright": 0.62, "spread": 0.10,
                 "foot": 0.12, "knob": 0.034, "of": "wrought_iron"},
        "logs": [
            ((0.0, 0.02), 0.09, (-0.150, 0.004), ("yaw", 2, 2, 0.0), (0.43, 0.02), 0.076),
            ((0.04, 0.02), 0.07, (0.005, 0.004), ("yaw", -3, 2, 0.0), (0.38, 0.02), 0.064),
            ((-0.05, 0.02), 0.06, (0.130, 0.004), ("yaw", 4, 3, 0.0), (0.31, 0.02), 0.043),
            ((-0.09, 0.03), 0.24, (-0.020, 0.010), ("yaw", -30, 7, 0.0), (0.32, 0.02), 0.058),      # (criss-cross: see the Victorian's)
            ((0.11, 0.03), 0.23, (-0.010, 0.010), ("yaw", 25, 7, 0.0), (0.29, 0.02), 0.047),
        ],
        "mirror": True,
        "new_log": {"length": (0.62, 0.76), "radius": (0.050, 0.062)},
        "foot": (0.36, 0.22),
        "fire": {"scale": 1.3},                         # (its gas box: the pile is 0.84 m wide; the lay is as it was)
        "air": {"draught": (1.0, 0.05), "flue": 0.45},
        "room": {"bounce": 0.004, "fill": 1.5, "typical": 0.005},
    },
    # A cosy Victorian parlour's: a 38 in cast-iron tiled register grate.  The fire is 16 in wide in a firebrick
    # box behind three bars, 6 in off the hearth over an ash-pan cover; a canopy over it; a panel of five pressed
    # 6 in tiles splayed each side; a quarry-tiled hearth; a painted mantel's jambs.  Small split logs.
    "victorian": {
        "label": "Victorian grate",
        "view": {"cam": (0.0, 0.50, 2.2), "height": 0.874, "floor_at": 0.322},   # (owner's framing, 23 Dec; was 0.95, 0.38)
        "drop": 0.16,
        "back": {"z": -0.15, "half_width": 0.20, "of": "firebrick", "soot": 1.04, "soot_reach": 1.3},
        "plate": {"z": 0.17, "half_width": 0.20, "height": 0.40, "arch": 0.06, "of": "cast_iron"},
        "front": {"z": 0.27, "half_width": 0.315, "height": 0.60, "of": "cast_iron", "band": 0.11,
                  "surround": "mahogany", "band2": 0.19, "wall": "wallpaper"},
        "cast": True,
        # the hood over the fire (cast, gadrooned); before the wall: the mantel's jambs (a sunk panel on each, on a
        # plinth block) and the skirting
        "pieces": [("box", (0.0, 0.550, 0.222), (0.214, 0.054, 0.046), "cast_iron", {"carve": 15})],
        "front_pieces": [p for sx in (-1.0, 1.0) for p in (
            ("box", (sx * 0.515, 0.62, 0.290), (0.080, 0.63, 0.020), "mahogany", {"carve": 10}),
            ("box", (sx * 0.515, -0.095, 0.300), (0.095, 0.065, 0.030), "mahogany"),
            ("box", (sx * 0.515, -0.019, 0.296), (0.090, 0.011, 0.026), "mahogany", {"carve": 11}),
            ("box", (sx * 0.93, -0.085, 0.280), (0.32, 0.075, 0.010), "mahogany"),
            ("box", (sx * 0.93, -0.002, 0.279), (0.32, 0.008, 0.009), "mahogany", {"carve": 11}))],
        "cheeks": ("firebrick", "tile"),
        "tile": (0.26, 0.04, 0.03),
        "floor": "cast_iron", "hearth": "quarry_tile",
        "grate": {"half_width": 0.20, "back": -0.15, "front": 0.178, "bar": 0.008, "bars": (0.030, 0.078, 0.126),
                  "grid": {"pitch": 0.022, "bar": 0.010, "depth": 0.014},
                  "fret": {"pitch": 28, "slot": 12}, "of": "cast_iron"},
        "logs": [
            ((0.0, 0.006), 0.038, (-0.100, 0.003), ("yaw", 1, 1.5, 0.0), (0.160, 0.008), 0.038),
            ((0.008, 0.006), 0.036, (-0.020, 0.003), ("yaw", -1.5, 1.5, 0.0), (0.150, 0.008), 0.036),
            # (the front one slim, the two over them criss-cross: five logs square across the bars were a wall, the flames
            # getting out thin at its ends and the room dark from the sixth minute till a log leant on it: 23 Dec)
            ((-0.008, 0.006), 0.028, (0.090, 0.003), ("yaw", 2, 2.5, 0.0), (0.150, 0.008), 0.028),
            ((-0.045, 0.010), 0.10, (-0.030, 0.006), ("yaw", -42, 9, 0.0), (0.125, 0.008), 0.031),
            ((0.055, 0.010), 0.10, (-0.020, 0.006), ("yaw", 36, 9, 0.0), (0.120, 0.008), 0.028),
        ],
        "mirror": True,
        # its sheets 2 cm forward: the front one in the air between the front log and the bars, where the flames
        # lick up the front log's face (owner, 22 Dec: "victorian fire as it loads shows no flames licking around
        # the front of the fuel---why?")
        # A small grate's fire is a small fire (owner, 22 Dec: "Victorian fire still too big ... doesn't flicker fast
        # enough ... something just not right about it"): its gas box at 0.7 of the hearth's, so its cells are finer and
        # its flames shorter and quicker (flame-top jump 0.11 of its height a frame, in the real footage's 0.10-0.15),
        # and 0.8 of the gas, started as it will settle (no first blaze).
        "new_log": {"length": (0.24, 0.30), "radius": (0.028, 0.036)},
        "foot": (0.24, 0.19),
        # Its gas box is 0.8 of the brick hearth's (owner, 22 Dec: "Victorian fire still somewhat too large": as laid
        # its flames stood 0.17 m over its logs and reached the top of its arch, 0.31 m).  A basket 0.4 m wide has a
        # fire that much smaller than a hearth's, and the same cells over less room draw it finer: about 0.13 m over
        # the logs, 0.21 m at most, and it holds for hours on every lay tried.  At 0.7 it is smaller again (0.13 m,
        # 0.19 m) but sags to nothing for a window on two lays in three.  (Tried first, and no good: less gas,
        # which starves it inside five minutes; more air to the gas, which shortens the flames, cools the wood and
        # puts it out: this fire has a high state and a low one and little between.)
        # (open in front, 2 cm forward: flames climb the front log's face.  Less gas, or a 0.7 box, or the face's gas
        # at 0.5, each put it out at 40-50 min on the laptop's gate, 22 Dec: gate.py)
        "fire": {"z": 0.02, "open_front": True, "scale": 0.7},
        # (under: its bed has the air that comes up through a basket's bars.  Without it the bed was a hearth
        # floor's, choked by its logs and its ash, and on 5 lays of 8 this fire faded to a tenth of its gas and a
        # dark bed inside half an hour: 22 Dec evening)
        "air": {"draught": (0.6, 0.0), "flue": 0.40, "under": 1.0},
        "room": {"bounce": 0.03, "hearth_bounce": 80.0, "fill": 45.0},      # (5 till 24 Dec: past its tiles all was black; owner: "a smidgen" of ambient)
    },
    # A palace drawing room's: a George III chimneypiece of statuary marble with Siena slips, after the columnar
    # ones of the 1770s-90s (looked up 21 Dec: openings 96 x 93 cm to 126 x 104 cm; overall 128-156 cm high by
    # 162-213 cm wide; shelves 20-48 cm deep; "freestanding columns on block feet with Ionic capitals", "detached
    # fluted columns ... beneath corner blockings", "centre tablet", "inlaid fluting").  The opening is 1.02 m
    # wide and 0.97 m high; a fluted Ionic column 0.10 m thick and 9.3 diameters high stands on a plinth block each
    # side; the entablature (a quarter of the column, with the shelf) breaks forward over each, a patera on each
    # block; the frieze is fluted, with a tablet of an oval patera and swags; a dentilled cornice; the shelf 1.79 m
    # long and 0.27 m deep, 1.31 m off the hearth.  A brick chamber; the fire in a dog grate, a basket two feet
    # wide on corner standards with brass finials and polished steel bars.  Seen from further off than the rest, to
    # take the whole of it in.
    "palace": {
        "label": "Marble chimneypiece",
        "view": {"cam": (0.0, 0.50, 4.6), "height": 1.35, "floor_at": 0.30},   # (owner, 23 Dec: zoom 1.2 as its 1; was 1.62, 0.36)
        "drop": 0.20,
        "back": {"z": -0.32, "half_width": 0.36, "of": "brick", "soot": 0.9, "soot_reach": 1.0},
        "front": {"z": 0.42, "half_width": 0.51, "height": 0.77, "reveal": 0.10, "of": "siena", "band": 0.09,
                  "surround": "marble", "band2": 0.215, "wall": "plaster"},
        "chimneypiece": {
            "of": "marble", "plinth": (0.20, 0.13, 0.19),
            "column": {"x": 0.715, "diameter": 0.10, "top_diameter": 0.086, "base": 0.046, "height": 0.93, "capital": 0.045},
            "architrave": 0.06, "frieze": 0.085, "cornice": 0.07, "break": 0.075,
            "tablet": (0.34, 0.115, 0.03),
            "shelf": {"half_width": 0.895, "depth": 0.27, "thick": 0.035},
        },
        "cheeks": ("brick", "marble"),
        "floor": "flagstone", "hearth": "marble",
        "grate": {"half_width": 0.30, "back": -0.19, "front": 0.175, "bar": 0.0075, "bars": (0.035, 0.085, 0.135, 0.185),
                  "grid": {"pitch": 0.030, "bar": 0.012, "depth": 0.016},
                  "of": "cast_iron", "bars_of": "steel", "post": 0.014, "post_top": 0.30, "finial": 0.028,
                  "finial_of": "brass", "side_top": 0.22, "side_bars": (0.06, 0.135)},
        "logs": [
            ((0.0, 0.012), 0.055, (-0.108, 0.004), ("yaw", 1.5, 2, 0.0), (0.25, 0.012), 0.055),
            ((0.015, 0.012), 0.050, (0.000, 0.004), ("yaw", -2, 2, 0.0), (0.23, 0.012), 0.050),
            ((-0.015, 0.012), 0.045, (0.100, 0.004), ("yaw", 1.5, 2, 0.0), (0.22, 0.012), 0.045),
            ((0.02, 0.015), 0.15, (-0.055, 0.006), ("yaw", -4, 3, 0.0), (0.21, 0.012), 0.046),
            ((-0.03, 0.015), 0.14, (0.052, 0.006), ("yaw", 8, 3, 0.0), (0.18, 0.012), 0.040),
        ],
        "mirror": True,
        "new_log": {"length": (0.34, 0.44), "radius": (0.036, 0.048)},
        "foot": (0.30, 0.20),
        "air": {"draught": (0.8, 0.0), "flue": 0.35},
        # (lit by the fire: the marble falls into shadow away from it, a little of the room's light on it.  Owner, 22
        # Dec: "ambient light etc. for palace is awful ... most of the rest should be somewhat in shadow")
        "room": {"bounce": 0.03, "bounce_reach": 0.5, "hearth_bounce": 20.0, "fill": 0.3, "lift_max": 1.5,
                 "typical": 0.008},
    },
    # A fire out of doors at night: trodden earth, a ring of field stones a metre across, the logs laid criss-cross
    # (two, two across them, one on top); nothing behind it but the dark, no flue, the wind.
    "bonfire": {
        "label": "Bonfire",
        "view": {"cam": (0.0, 0.75, 3.0), "height": 1.15, "floor_at": 0.22},
        "floor": "earth",
        "ring": {"radius": 0.52, "stones": 11, "size": 0.085, "of": "fieldstone"},
        "logs": [
            ((-0.02, 0.015), 0.055, (-0.120, 0.006), ("yaw", 9, 5, 0.0), (0.27, 0.02), 0.055),
            ((0.03, 0.015), 0.052, (0.122, 0.006), ("yaw", -8, 5, 0.0), (0.23, 0.02), 0.052),
            ((-0.14, 0.01), 0.16, (0.01, 0.008), ("yaw", 76, 6, 0.0), (0.23, 0.015), 0.048),
            ((0.13, 0.01), 0.16, (-0.01, 0.008), ("yaw", 104, 6, 0.0), (0.20, 0.015), 0.046),
            ((0.0, 0.015), 0.25, (0.005, 0.008), ("yaw", 14, 7, 0.0), (0.21, 0.015), 0.043),
        ],
        "mirror": True,
        "new_log": {"length": (0.48, 0.62), "radius": (0.048, 0.062)},
        "fire": {"scale": BONFIRE_SCALE, "slots": BONFIRE_SLOTS, "logs": BONFIRE_LOGS},
        "foot": (0.34, 0.22),
        # (open sky: its own column draws.  A garden bonfire is smoky: a pile's margins smoulder and die back, and
        # its smoke is mostly tar droplets, the pale kind (piles: about 17 g a kg of wood against 9 for open burns);
        # with no chimney to take it, it lingers and goes where the breeze takes it, at face height downwind.
        # The breeze: 1.4 m/s at a metre, Beaufort 2 (owner, 22 Dec: "bonfire nowhere near smoky enough ... do we
        # model ambient breeze? we ought to")
        "air": {"draught": (1.0, 0.20), "flue": 0.0, "plume": 1.0, "wind": 0.7, "shift": 0.0,
                "smoky": 7.0, "smoke_thin": 0.08, "thin_cool": 0.6,
                # (lit by the fire alone, at night, with no walls to send it back: bright just over the flames, a
                # dark veil above.  Owner, 22 Dec: "your smoke is rendered as if it's luminescent")
                "smoke_lit": 0.25,
                # (an open fire's turbulent plume mixes its smoke into soft masses, not a chimney's wisps: owner, 22
                # Dec, "smoke is a bit wispy now")
                "smoke_spread": 3.0},   # (owner, 22 Dec: "outdoor smoke not thick enough")
        "room": {"bounce": 0.0, "fill": 6.0},
    },
    # A wood stove (owner, 23 Dec: "a more conventional wood stove (where you can see the fire a bit through a
    # window)"): a cast-iron box stove, 0.54 m wide and 0.68 m high on its legs, standing on a slate hearth in a
    # brick inglenook a metre wide under an oak beam.  Its fire is a Victorian grate's (a firebox 0.4 m wide behind
    # firebrick, air up through the bed: the same gas box and the same lay, which hold for hours: gate.py); it is
    # seen through the door's glass, whose soot thickens from the airwash's clean middle to the frame.  The stove
    # closes the fire in: its light leaves by the glass.
    "stove": {
        "label": "Wood stove",
        "view": {"cam": (0.0, 0.28, 2.6), "height": 0.674, "floor_at": 0.186},   # (owner's framing, 23 Dec: zoom 2.15 of 1.45, 0.40)
        "drop": 0.24,
        "back": {"z": -0.42, "half_width": 0.50, "of": "hearth_brick", "soot": 0.5, "soot_reach": 1.6},
        "front": {"z": 0.42, "half_width": 0.50, "height": 0.80, "of": "plaster", "wall": "plaster"},
        "cheeks": ("hearth_brick", "hearth_brick"),
        "floor": "slate", "hearth": "slate",
        "stove": {"half_width": 0.27, "top": 0.43, "bottom": -0.12, "face": 0.17, "back": -0.17,
                  "window": (0.165, 0.012, 0.25), "door": (0.215, -0.03, 0.30)},
        "front_pieces": [("box", (0.0, 0.90, 0.445), (0.68, 0.10, 0.035), "oak_beam")],
        "bed": (0.20, -0.138, 0.15),
        "planes": [(1.0, 0.0, 0.0, -0.195), (-1.0, 0.0, 0.0, -0.195), (0.0, 0.0, -1.0, -0.15)],
        "pile_back": -0.135,
        "logs": [
            ((0.0, 0.006), 0.038, (-0.090, 0.003), ("yaw", 1, 1.5, 0.0), (0.160, 0.008), 0.038),
            ((0.008, 0.006), 0.036, (-0.012, 0.003), ("yaw", -1.5, 1.5, 0.0), (0.150, 0.008), 0.036),
            ((-0.008, 0.006), 0.029, (0.084, 0.003), ("yaw", 2, 2.5, 0.0), (0.150, 0.008), 0.029),      # (criss-cross: see the Victorian's)
            ((-0.045, 0.010), 0.10, (-0.026, 0.006), ("yaw", -40, 9, 0.0), (0.125, 0.008), 0.031),
            ((0.055, 0.010), 0.10, (-0.016, 0.006), ("yaw", 34, 9, 0.0), (0.120, 0.008), 0.029),
        ],
        "mirror": True,
        "new_log": {"length": (0.24, 0.30), "radius": (0.028, 0.036)},
        "foot": (0.20, 0.13),
        "fire": {"z": 0.02, "open_front": True, "scale": 0.7},
        "air": {"draught": (0.6, 0.0), "flue": 0.40, "under": 1.0},
        "lamps": [((0.0, 1.6, 1.1), -150.0, 1.2)],     # (owner, 23 Dec: "the stove surround is a bit dark": the room's own light, in the ceiling before it)
        "room": {"bounce": 0.03, "hearth_bounce": 30.0, "fill": 28.0, "brightest": 0.35},
        "feed": 0.0,       # (a log goes in at the door, from in front)
    },
    # A hanging fireplace (owner, 23 Dec: "a modern hanging fireplace ... in a luxury alpine environment e.g. a
    # luxury ski chalet"; "has it in the corner of a room"; "logs below, window outside, in a corner"): a lens of
    # black steel 1.25 m across, hung from its flue 0.47 m over an oak floor, its mouth round the front; under it a
    # stack of split logs on a round steel plate.  It hangs in the corner of a room (owner, 23 Dec: "a corner of a
    # nicely decorated luxury room, with attractive high end finish surfaces, NOT flat"): the long wall behind it is
    # travertine cut in flutes, the other walnut slats, brass let into the stone; a brass lamp on the slats throws its
    # light up and down them, and two spots in the ceiling wash down the stone (RIBS, A ROOM'S LAMPS).  Its fire is the brick hearth's (the same gas box and
    # the same lay: they hold for hours), laid on the dish's floor.
    "hanging": {
        "label": "Hanging fireplace",
        # (owner's framing, 23 Dec: zoom 1.6, shift -0.2 of 1.70, 0.80)
        "view": {"cam": (0.0, 0.18, 3.0), "height": 1.0625, "floor_at": 0.2875},
        "drop": 0.62,
        # a room's corner behind it (owner: "I specified a CORNER installation"), off to the right of the hood,
        # where it shows (the long wall behind it turned a little, the other wall coming round at a right angle, seen at a slant down the picture's right side)
        "back": {"z": -1.5, "corner": (0.30, 3.33, 0.70), "of": "fluted_travertine", "of_right": "walnut_slats", "soot": 0.0, "soot_reach": 0.01},
        "feed": -0.40,     # (a log goes in at the mouth, which faces this far round: HANG_YAW)
        "floor": "oak", "hearth": "oak",
        "hang": {"radius": 0.625, "half_height": 0.27, "centre": 0.12, "flue": 0.11, "ceiling": 3.0, "of": "black_steel",
                 "lamp": ((0.844, 0.58, -0.760), 0.13, 0.030),
                 "plate": 0.62, "stack": {"rows": (4, 3, 2), "radius": (0.050, 0.060), "length": (0.32, 0.40)}},
        "bed_r": 0.560,
        # the light from the wall lamp's two ends, up and down the slats, and from two spots in the ceiling that wash
        # down the stone, 0.13 m off it
        "lamps": [((0.844, 0.715, -0.760), 90.0, 0.80), ((0.844, 0.445, -0.760), -90.0, 0.80),
                  ((-0.62, 1.72, -0.968), -320.0, 0.36), ((0.10, 1.72, -1.184), -320.0, 0.36)],
        "planes": [(1.0, 0.0, 0.0, -0.42), (-1.0, 0.0, 0.0, -0.42), (0.0, 0.0, -1.0, -0.30)],
        "pile_back": -0.32,
        "logs": [
            ((-0.02, 0.015), 0.060, (-0.110, 0.008), ("yaw", 6, 5, 0.0), (0.265, 0.02), 0.060),
            ((0.085, 0.015), 0.050, (0.108, 0.008), ("yaw", -5, 5, 0.0), (0.170, 0.015), 0.050),
            ((-0.03, 0.02), 0.164, (0.0, 0.0), ("yaw", 62, 7, 0.0), (0.20, 0.015), 0.048),
            ((-0.185, 0.01), 0.128, (-0.02, 0.0), ("axis", (0.816, 0.527, -0.238)), (0.175, 0.0), 0.044),
            ((0.215, 0.015), 0.036, (0.165, 0.01), ("yaw", -28, 8, 0.0), (0.105, 0.0), 0.036),
        ],
        "mirror": True,
        "new_log": {"length": (0.34, 0.46), "radius": (0.042, 0.054)},
        "foot": (0.32, 0.19),
        "air": {"draught": (1.0, 0.0), "flue": 0.5},
        "room": {"bounce": 0.03, "fill": 5.0, "lift_max": 2.0},   # (and its lamps)
    },
}


def _stove_pieces(s: dict, drop: float) -> list:
    """A box stove: the front casting round its window, the door standing proud of it with the window's glass, the top
    plate, sides, back and ash pan, a firebrick liner and the baffle over the fire, legs, the ash lip, the handle,
    the air control, the flue."""
    bw, top, bot, fz, zb = s["half_width"], s["top"], s["bottom"], s["face"], s["back"]
    w, y0, y1 = s["window"]
    dw, d0, d1 = s["door"]
    zf, zd = fz - 0.01, fz + 0.008
    out = [_piece("box", (-(bw + w) / 2, (top + bot) / 2, zf), ((bw - w) / 2, (top - bot) / 2, 0.01), "cast_iron"),
           _piece("box", ((bw + w) / 2, (top + bot) / 2, zf), ((bw - w) / 2, (top - bot) / 2, 0.01), "cast_iron"),
           _piece("box", (0.0, (top + y1) / 2, zf), (w, (top - y1) / 2, 0.01), "cast_iron"),
           _piece("box", (0.0, (y0 + bot) / 2, zf), (w, (y0 - bot) / 2, 0.01), "cast_iron"),
           _piece("box", (-(dw + w) / 2, (d1 + d0) / 2, zd), ((dw - w) / 2, (d1 - d0) / 2, 0.008), "cast_iron"),
           _piece("box", ((dw + w) / 2, (d1 + d0) / 2, zd), ((dw - w) / 2, (d1 - d0) / 2, 0.008), "cast_iron"),
           _piece("box", (0.0, (d1 + y1) / 2, zd), (w, (d1 - y1) / 2, 0.008), "cast_iron"),
           _piece("box", (0.0, (y0 + d0) / 2, zd), (w, (y0 - d0) / 2, 0.008), "cast_iron"),
           (0.0, (y0 + y1) / 2, fz - 0.002, w, (y1 - y0) / 2, 0.002, MATS["soot"], 9),              # the glass (its specks: soot)
           (0.0, 0.17, 0.012, 0.215, 0.17, 0.155, MATS["cast_iron"], 7),                         # the firebox: its flames
           _piece("box", (0.0, top + 0.012, 0.5 * (fz + zb)), (bw + 0.018, 0.012, 0.5 * (fz - zb) + 0.025), "cast_iron"),
           _piece("box", (-(bw - 0.006), (top + bot) / 2, 0.5 * (fz + zb)), (0.006, (top - bot) / 2, 0.5 * (fz - zb)), "cast_iron"),
           _piece("box", ((bw - 0.006), (top + bot) / 2, 0.5 * (fz + zb)), (0.006, (top - bot) / 2, 0.5 * (fz - zb)), "cast_iron"),
           _piece("box", (0.0, (top + bot) / 2, zb), (bw, (top - bot) / 2, 0.006), "cast_iron"),
           _piece("box", (0.0, (bot - 0.004) / 2, 0.0), (bw - 0.012, (-0.004 - bot) / 2, fz - 0.02), "cast_iron"),
           _piece("box", (0.0, 0.17, zb + 0.020), (0.21, 0.18, 0.012), "firebrick"),
           _piece("box", (-0.212, 0.17, 0.0), (0.012, 0.18, fz - 0.02), "firebrick"),
           _piece("box", (0.212, 0.17, 0.0), (0.012, 0.18, fz - 0.02), "firebrick"),
           _piece("box", (0.0, 0.335, -0.02), (0.21, 0.008, 0.125), "cast_iron"),
           _piece("box", (0.0, -0.045, fz + 0.03), (0.20, 0.006, 0.03), "cast_iron"),
           _piece("box", (0.19, 0.135, fz + 0.034), (0.007, 0.05, 0.007), "steel"),
           _piece("box", (0.0, -0.085, fz + 0.012), (0.018, 0.018, 0.010), "steel"),
           _piece("bar", 1, (0.0, top + 0.024 + 0.6, -0.03), 0.6, 0.0625, "cast_iron")]
    for sx in (-1.0, 1.0):
        out.append(_piece("box", (sx * 0.225, (bot - drop) / 2, 0.5 * (fz + zb) + 0.10), (0.022, (bot + drop) / 2, 0.022), "cast_iron"))
    return out


def _hang_pieces(h: dict, drop: float) -> list:
    """A hanging fireplace: its body (piece shape 8: fp_hang_hit), the flue from the flare's waist to the ceiling,
    the round plate on the floor under it, and a stack of split logs on the plate."""
    A, Bl, yc, a, of = h["radius"], h["half_height"], h["centre"], h["flue"], h["of"]
    rj = 0.832 * A                                       # (HANG_RJ: the kernel's)
    yj = Bl * math.sqrt(1.0 - 0.832 ** 2)
    S = A * A * yj / (Bl * Bl)
    y0 = yc + yj + (rj * rj - a * a) / S                 # the flare's waist: the flue starts here
    top = h["ceiling"]
    out = [(0.0, yc, 0.0, A, Bl, a, MATS[of], 8),
           _piece("bar", 1, (0.0, 0.5 * (y0 + top), 0.0), 0.5 * (top - y0), a, of)]
    fy = -drop
    if h.get("plate"):
        out.append(_piece("bar", 1, (0.0, fy + 0.003, 0.0), 0.003, h["plate"], of))          # (a disc)
    if h.get("lamp"):                                    # a brass lamp on the wall beside it, open at both ends; its arm
        (x, y, z), hh, r = h["lamp"]
        out += [_piece("bar", 1, (x, y, z), hh, r, "brass_lamp"), _piece("bar", 0, (x + 0.045, y, z), 0.04, 0.007, "brass")]
    st = h.get("stack")
    if st:
        rng = np.random.default_rng(23)
        r0, r1 = st["radius"]
        l0, l1 = st["length"]
        y = fy + 0.006
        rows = st["rows"]
        pitch = 2.0 * r1 + 0.004
        for i, n in enumerate(rows):
            rr = [float(rng.uniform(r0, r1)) for _ in range(n)]
            yrow = y + (r1 if i == 0 else r1 + i * pitch * 0.87)
            for j in range(n):
                x = (j - 0.5 * (n - 1)) * pitch + float(rng.uniform(-0.006, 0.006))
                hl = 0.5 * float(rng.uniform(l0, l1))
                z = float(rng.uniform(-0.03, 0.03)) + 0.05
                out.append(_piece("bar", 2, (x, yrow - (r1 - rr[j]), z), hl, rr[j], "firewood"))
    return out


def _piece(kind: str, *a, carve: int = 0) -> tuple:
    """One piece of ironwork or stone, as the kernels take it: centre, half sizes, material, shape (+ 10 x what is
    carved on it: fp_relief's kinds; 8 a torus, 9 a scotia; a shaft is fluted)."""
    if kind == "bar":                                    # axis (0 1 2), centre, half length, radius, what of
        axis, c, hl, r, of = a
        h = [r, r, r]
        h[axis] = hl
        return (*c, *h, MATS[of], 1 + axis + 10 * carve)
    if kind == "shaft":                                  # centre, radius at the foot, half length, radius at the top
        c, r0, hl, r1, of = a
        return (*c, r0, hl, r1, MATS[of], 5 + 10 * carve)
    if kind == "slotted":                                # centre, half sizes, what of; its slots' pitch and width, mm
        c, h, of, pitch, slot = a
        return (*c, *h, MATS[of], 6 + 10 * (100 * int(pitch) + int(slot)))
    c, h, of = a
    return (*c, *h, MATS[of], (4 if kind == "lump" else 0) + 10 * carve)


def _chimneypiece_pieces(c: dict, front: dict, drop: float) -> list:
    """A carved chimneypiece's marble, standing before the front: each side a plinth block, an attic base (torus,
    scotia, torus), a fluted shaft, an Ionic capital (an echinus of eggs and darts between two volutes, an
    abacus); over them the entablature, breaking forward over each column: architrave, a fluted frieze with a
    tablet and a patera on each block, a dentilled cornice; the shelf.  Heights are from the hearth."""
    of, z2 = c["of"], front["z"]
    Y = lambda v: v - drop  # noqa: E731
    pw, ph, pd = c["plinth"]
    col = c["column"]
    x0, rb, rt = col["x"], 0.5 * col["diameter"], 0.5 * col["top_diameter"]
    zc = z2 + 0.5 * pd                                   # the columns' axis
    y1 = ph + col["height"]                              # the columns' top: the architrave's foot
    ys0, ys1 = ph + col["base"], y1 - col["capital"]
    t1, sc, t2 = 0.41 * col["base"], 0.28 * col["base"], 0.31 * col["base"]
    ab = 0.30 * col["capital"]
    ech, rv = col["capital"] - ab, 0.60 * rt
    A, F, K, bk = c["architrave"], c["frieze"], c["cornice"], c["break"]
    tw, th, tp = c["tablet"]
    sh = c["shelf"]
    hwb = front["half_width"] + front["band"] + front["band2"]         # the body's half width
    g = 0.022                                            # the entablature's face stands this proud of the ground
    dz = 0.5 * pd + 1.4 * rt + 0.012                     # ... and this over a column
    out = []
    for sx in (-1.0, 1.0):
        x = sx * x0
        out.append(_piece("box", (x, Y(0.5 * ph), zc), (0.5 * pw, 0.5 * ph, 0.5 * pd), of, carve=10))
        out.append(_piece("bar", 1, (x, Y(ph + 0.5 * t1), zc), 0.5 * t1, 1.36 * rb, of, carve=8))
        out.append(_piece("bar", 1, (x, Y(ph + t1 + 0.5 * sc), zc), 0.5 * sc, 1.12 * rb, of, carve=9))
        out.append(_piece("bar", 1, (x, Y(ph + t1 + sc + 0.5 * t2), zc), 0.5 * t2, 1.22 * rb, of, carve=8))
        out.append(_piece("shaft", (x, Y(0.5 * (ys0 + ys1)), zc), rb, 0.5 * (ys1 - ys0), rt, of, carve=2))
        out.append(_piece("bar", 1, (x, Y(ys1 + 0.5 * ech), zc), 0.5 * ech, 1.28 * rt, of, carve=7))
        for vx in (-1.0, 1.0):
            out.append(_piece("bar", 2, (x + vx * 1.5 * rt, Y(y1 - ab - 0.75 * rv), zc), 1.36 * rt, rv, of,
                              carve=5 if vx > 0 else 6))
        out.append(_piece("box", (x, Y(y1 - 0.5 * ab), zc), (1.55 * rt, 0.5 * ab, 1.55 * rt), of, carve=11))
        # the entablature's break over the column
        out.append(_piece("box", (x, Y(y1 + 0.5 * A), z2 + 0.5 * dz), (bk, 0.5 * A, 0.5 * dz), of, carve=13))
        out.append(_piece("box", (x, Y(y1 + A + 0.5 * F), z2 + 0.5 * dz), (bk, 0.5 * F, 0.5 * dz), of, carve=2))
        out.append(_piece("box", (x, Y(y1 + A + F + 0.2 * K), z2 + 0.5 * (dz + 0.023)), (bk, 0.2 * K, 0.5 * (dz + 0.023)), of, carve=4))
        out.append(_piece("box", (x, Y(y1 + A + F + 0.7 * K), z2 + 0.5 * (dz + 0.083)), (bk + 0.012, 0.3 * K, 0.5 * (dz + 0.083)), of, carve=14))
        # the frieze between the break and the tablet, and what is left of it outside the break
        xi = x0 - bk
        out.append(_piece("box", (sx * 0.5 * (xi + 0.5 * tw), Y(y1 + A + 0.5 * F), z2 + 0.5 * g),
                          (0.5 * (xi - 0.5 * tw), 0.5 * F, 0.5 * g), of, carve=1))
        if hwb > x0 + bk + 0.004:
            out.append(_piece("box", (sx * 0.5 * (hwb + x0 + bk), Y(y1 + A + 0.5 * F), z2 + 0.5 * g),
                              (0.5 * (hwb - x0 - bk), 0.5 * F, 0.5 * g), of))
    out.append(_piece("box", (0.0, Y(y1 + 0.5 * A), z2 + 0.5 * g), (hwb, 0.5 * A, 0.5 * g), of, carve=13))
    out.append(_piece("box", (0.0, Y(y1 + A + F - 0.5 * th), z2 + 0.5 * (g + tp)), (0.5 * tw, 0.5 * th, 0.5 * (g + tp)), of, carve=3))
    out.append(_piece("box", (0.0, Y(y1 + A + F + 0.2 * K), z2 + 0.0225), (hwb, 0.2 * K, 0.0225), of, carve=4))
    out.append(_piece("box", (0.0, Y(y1 + A + F + 0.7 * K), z2 + 0.0525), (hwb + 0.012, 0.3 * K, 0.0525), of, carve=14))
    out.append(_piece("box", (0.0, Y(y1 + A + F + K + 0.5 * sh["thick"]), z2 + 0.5 * sh["depth"]),
                      (sh["half_width"], 0.5 * sh["thick"], 0.5 * sh["depth"]), of, carve=12))
    return out


def _grate_pieces(g: dict, drop: float) -> list:
    """A grate's ironwork: the bars across its front; then either the cover that closes it below (a register
    grate's), or a basket's corner standards with their finials, its back legs, side bars, bottom and back."""
    hw, zb, zf, r, of = g["half_width"], g["back"], g["front"], g["bar"], g["of"]
    bars_of = g.get("bars_of", of)
    out = [_piece("bar", 0, (0.0, y, zf), hw, r, bars_of) for y in g["bars"]]
    if g.get("fret"):                                    # (the cover's slots let the under-fire's air in, and its glow out)
        return out + [_piece("slotted", (0.0, -0.5 * drop - 0.004, zf), (hw + 0.012, 0.5 * drop - 0.004, 0.008), of,
                             g["fret"]["pitch"], g["fret"]["slot"])]
    post, top, side = g["post"], g["post_top"], g["side_top"]
    zm, zh = 0.5 * (zb + zf), 0.5 * (zf - zb)
    for sx in (-1.0, 1.0):
        x = sx * (hw + post)
        out.append(_piece("box", (x, 0.5 * (top - drop), zf), (post, 0.5 * (top + drop), post), of))
        out.append(_piece("lump", (x, top + 0.85 * g["finial"], zf), (g["finial"],) * 3, g["finial_of"]))
        out.append(_piece("box", (x, 0.5 * (side - drop), zb), (post, 0.5 * (side + drop), post), of))
        out += [_piece("bar", 2, (x, y, zm), zh, r, bars_of) for y in g["side_bars"]]
    # its bottom: a frame (front, back and side rails) round the grid of bars the bed lies on (the grid is the
    # bed's plane: fp_shadow lets the glow down through it)
    out.append(_piece("box", (0.0, -0.012, zf), (hw + post, 0.012, post), of))
    out.append(_piece("box", (0.0, -0.012, zb), (hw + post, 0.012, post), of))
    out += [_piece("box", (sx * (hw + 0.5 * post), -0.012, zm), (0.5 * post, 0.012, zh), of) for sx in (-1.0, 1.0)]
    out.append(_piece("box", (0.0, 0.5 * side, zb - 0.005), (hw, 0.5 * side, 0.005), of))            # its back
    return out


def _dog_pieces(d: dict) -> list:
    """A pair of fire-dogs: each a bar running back from an upright, on a back foot; the upright stands on a
    cross-piece over two legs and ends in a knob."""
    top, bar, zb, zf, up, of = d["top"], d["bar"], d["back"], d["front"], d["upright"], d["of"]
    h, foot, spread = 0.5 * bar, d["foot"], d["spread"]
    zu = zf + 1.2 * h                                    # the upright stands just in front of the bar's end
    out = []
    for sx in (-1.0, 1.0):
        x = sx * d["x"]
        out.append(_piece("box", (x, top - h, 0.5 * (zb + zf)), (h, h, 0.5 * (zf - zb)), of))
        out.append(_piece("box", (x, 0.5 * (top - bar), zb + h), (h, 0.5 * (top - bar), h), of))
        out.append(_piece("box", (x, 0.5 * (up + foot), zu), (1.2 * h, 0.5 * (up - foot), 1.2 * h), of))
        out.append(_piece("box", (x, foot - h, zu), (spread, h, 1.2 * h), of))
        out += [_piece("box", (x + fx * (spread - h), 0.5 * (foot - bar), zu), (h, 0.5 * (foot - bar), 1.2 * h), of)
                for fx in (-1.0, 1.0)]
        out.append(_piece("lump", (x, up + 0.8 * d["knob"], zu), (d["knob"],) * 3, of))
    return out


def _ring_pieces(r: dict) -> list:
    """A ring of stones, each its own size, half sunk in the ground (the same stones every time: it is a place)."""
    rng = np.random.default_rng(20261221)
    out = []
    for i in range(r["stones"]):
        a = 2.0 * math.pi * (i + rng.uniform(-0.18, 0.18)) / r["stones"] + 0.3
        s = r["size"] * rng.uniform(0.8, 1.25)
        h = (s * rng.uniform(0.95, 1.4), s * rng.uniform(0.6, 0.85), s * rng.uniform(0.85, 1.2))
        rad = r["radius"] + 0.5 * (h[0] + h[2]) + rng.uniform(-0.02, 0.02)
        out.append(_piece("lump", (rad * math.cos(a), 0.45 * h[1], rad * math.sin(a)), h, r["of"]))
        for k in range(2):
            if rng.uniform() < (0.75, 0.3)[k]:
                s2 = s * rng.uniform(0.32, 0.6)
                a2 = a + (math.pi / r["stones"]) * rng.uniform(0.6, 1.3) * (1 if k == 0 else -0.5)
                r2 = rad + rng.uniform(-0.5, 1.2) * h[0] * (1.0 if k == 0 else 1.6)
                h2 = (s2 * rng.uniform(0.9, 1.5), s2 * rng.uniform(0.55, 0.9), s2 * rng.uniform(0.8, 1.3))
                out.append(_piece("lump", (r2 * math.cos(a2), 0.40 * h2[1], r2 * math.sin(a2)), h2, r["of"]))
    return out


_CC_OPTS = ("--std=c++14", "--use_fast_math")


def _across(screens: list[str]) -> list[str]:
    """A room's screens from left to right as they are looked at: by where the Room map has them (a Lab screen stands
    where its ``live.fixture`` does); if it does not say for every one, as rooms.json lists them."""
    try:
        def read(name: str) -> dict:
            p = smconfig.path("lights", name)
            return (smconfig.read_data(p) or {}) if p.is_file() else {}
        put = smconfig.deep_merge(read("space.added.yaml"), read("space.yaml")).get("appliances") or {}
        fix = smconfig.deep_merge(read("fixtures.added.yaml"), read("fixtures.yaml")).get("fixtures") or {}
        tv = {f["screen"]: n for n, f in fix.items() if isinstance(f, dict) and f.get("type") == "sm-screen" and f.get("screen")}
        at = {}
        for d in smconfig.destinations():
            pl = put.get((d.get("live") or {}).get("fixture") or tv.get(d["id"])) if d["id"] in screens else None
            if pl:
                right = np.cross(np.asarray(pl["plane"]["up"], float), np.asarray(pl["plane"]["normal"], float))
                at[d["id"]] = float(right @ np.asarray(pl["at"], float))
        if len(at) == len(screens):
            return sorted(screens, key=at.get)
    except Exception as e:  # noqa: BLE001 - the picture never waits on the Room map
        log.warning("log_fire: the Room map does not say where the screens hang (%s)", e)
    return list(screens)


def mirrored(screen: str | None) -> bool:
    """Two screens in one room (owner, 23 Dec: "the fireplaces probably need to be h-flipped ... one of them ... else the
    set up looks too similar across the two screens"): the left one is drawn mirrored, so the two face each other."""
    if not screen:
        return False
    try:
        for r in smconfig.rooms().values():
            row = [x for x in r.get("screens") or [] if isinstance(x, str)]
            if screen in row and len(row) > 1:
                return _across(row).index(screen) % 2 == 0
    except Exception as e:  # noqa: BLE001
        log.warning("log_fire: no rooms to go by (%s): not mirrored", e)
    return False


def _mirror_src() -> str:
    """The three kernels that write the output, writing each row from its other end: the same text, a module of its own
    (a second to build), so the mirrored picture costs nothing and the big kernels are the same ones."""
    out = []
    for name in ("lf_up2", "lf_fin2", "lf_fin"):
        i = _SRC.index(f"void {name}(")
        t = 'extern "C" __global__\n' + _SRC[i:_SRC.index("\n}\n", i) + 3]
        for a, b, n in {"lf_up2": (("(2 * w) + 2 * x;", "(2 * w) + 2 * (w - 1 - x);", 1), ("o[0] =", "o[@] =", 2), ("o[1] =", "o[0] =", 2), ("o[@] =", "o[1] =", 2)),
                        "lf_fin2": (("uchar4* o = dst + at;", "uchar4* o = dst + (size_t)(2 * y) * W2 + 2 * (w - 1 - x);", 1),
                                    ("LF_FIN(o[0],", "LF_FIN(o[@],", 1), ("LF_FIN(o[1],", "LF_FIN(o[0],", 1), ("LF_FIN(o[@],", "LF_FIN(o[1],", 1),
                                    ("LF_FIN(o[W2],", "LF_FIN(o[@],", 1), ("LF_FIN(o[W2 + 1],", "LF_FIN(o[W2],", 1), ("LF_FIN(o[@],", "LF_FIN(o[W2 + 1],", 1)),
                        "lf_fin": (("    dst[at] = ", "    dst[(size_t)y * W + (W - 1 - x)] = ", 1),)}[name]:
            assert t.count(a) == n, (name, a, t.count(a))
            t = t.replace(a, b)
        out.append(t)
    return "\n".join(out)
_AHEAD = {"started": False}


def _build_ahead(ctx) -> None:
    """Build the kernels of every other fireplace now, in the background.  A fireplace whose fire is another size
    (the bonfire) has its own build of them, about 19 s of compiling the first time after this file changes.  Left
    to the change of fireplace, that ran inside the render loop: the worker gave no frame and no answer for longer
    than its 10 s, was killed, and the screen fell back to art (owner, 21 Dec: "switching to bonfire still often
    causes a crash (fails over to art mode)").  The compiler does not hold up the render thread (measured: 1,060
    frames while it built, the longest 25 ms).  A change asked for before it has finished waits for it, as before."""
    if _AHEAD["started"]:
        return
    _AHEAD["started"] = True
    sizes = sorted({_build_of(fireplace(n)) for n in FIREPLACES})

    def run():
        _AHEAD["busy"] = True
        try:
            with ctx.device:
                for build in sizes:
                    t0 = time.monotonic()
                    raw_module(_src_for(*build), _CC_OPTS).get_function("lf_vel")
                    if time.monotonic() - t0 > 1.0:
                        log.info("log_fire: kernels for a fire x%.2g with %d logs built ahead in %.1f s",
                                 build[0], build[1], time.monotonic() - t0)
        except Exception:
            _AHEAD["started"] = False
            log.exception("log_fire: building the other fireplaces' kernels ahead failed")
        finally:
            _AHEAD["busy"] = False

    threading.Thread(target=run, name="log_fire-build", daemon=True).start()


# Piles laid beforehand: fireplace -> [(seed, its logs at rest)].  Laying a fire (each log lowered on and left to roll
# to rest) is 3-8 s of the 5-10 s a fire takes to set up, and between two fires the screen is black for all of it
# (layers.DarkSwitchLayer).  So once a fire is burning, one lay of each fireplace is made ready in the background,
# one at a time at the lowest priority; each is used once, so a fire is still laid anew every time it is lit.
_LAID: dict[str, list] = {}
_LAYING = threading.Lock()
LAY_AHEAD_WAIT_S = 12.0     # after a fire is set up: its switch is over and its first seconds are done
LAY_STILL_M = 0.004         # put back as it lay, no log of it moves more than this: at rest


def _new_pile(fp: dict):
    return make_pile(fp["slots"], back_z=fp["pile_back"], planes=fp["planes"], feed=fp.get("feed"))


def _lay_pile(fp: dict, seed: int, laid: Any = None, low: bool = False):
    """The fireplace's pile, laid by `seed` and come to rest; or put back as it lay (`laid`: its logs at rest)."""
    pile = _new_pile(fp)
    if low and getattr(pile, "_p", None) is not None:
        os.setpriority(os.PRIO_PROCESS, pile._p.pid, 19)
    if laid is None:
        for j, g in enumerate(build_pile(seed, fp["name"])):
            pile.lay(j, g)
            pile.settle(6.0)
        return pile
    for j, g in enumerate(laid):
        if g[7] > 0:
            pile.put(j, g)
    pile.settle(6.0 if low else 0.0)
    return pile


def _lay_ahead() -> None:
    def run():
        if not _LAYING.acquire(blocking=False):
            return
        try:
            time.sleep(LAY_AHEAD_WAIT_S)
            for name in FIREPLACES:
                if _LAID.get(name):
                    continue
                fp, seed = fireplace(name), secrets.randbits(30)
                pile = _lay_pile(fp, seed, low=True)
                rest = pile.poses()
                pile.close()
                for _ in range(4):                       # (put back it wakes, and may creep: until it does not)
                    pile = _lay_pile(fp, seed, rest, low=True)
                    was, rest = rest, pile.poses()
                    pile.close()
                    if np.abs(rest[:, :3] - was[:, :3]).max() < LAY_STILL_M:
                        break
                _LAID.setdefault(name, []).append((seed, rest))
                time.sleep(1.0)
        except Exception:
            log.exception("log_fire: laying the next fires ahead failed (they are laid when lit)")
        finally:
            _LAYING.release()

    threading.Thread(target=run, name="log_fire-lay", daemon=True).start()


def fireplace(name: str) -> dict:
    """A style's entry made ready for the scene: its framing, what the pile rests on and against, what follows
    for the air, and the block of numbers the kernels draw the place from (CP[FP_AT:])."""
    st = FIREPLACES[name]
    kind = 0 if name == DEFAULT_STYLE else 1
    drop = float(st.get("drop", 0.0))
    back, front, plate = st.get("back"), st.get("front"), st.get("plate")
    grate, dogs = st.get("grate"), st.get("dogs")
    pieces = []
    if grate:
        pieces += _grate_pieces(grate, drop)
    if dogs:
        pieces += _dog_pieces(dogs)
    if st.get("ring"):
        pieces += _ring_pieces(st["ring"])
    if st.get("stove"):
        pieces += _stove_pieces(st["stove"], drop)
    if st.get("hang"):
        pieces += _hang_pieces(st["hang"], drop)
    def tabled(p):                                       # (a piece in a style's entry: a last {"carve": n} is what is cut on it)
        return _piece(*[x for x in p if not isinstance(x, dict)], **next((x for x in p if isinstance(x, dict)), {}))
    pieces += [tabled(p) for p in st.get("pieces", ())]
    nin = len(pieces)                                    # (the rest stand before the wall: see the pieces' hook)
    pieces += [tabled(p) for p in st.get("front_pieces", ())]
    cpc = st.get("chimneypiece")
    if cpc:
        pieces += _chimneypiece_pieces(cpc, front, drop)
    assert len(pieces) <= MAXBOX, f"{name}: {len(pieces)} pieces, room for {MAXBOX}"
    F = {k: 0.0 for k in _FP}
    F["KIND"] = kind
    F["FY"] = -drop
    F["FOOTX"], F["FOOTZ"] = st["foot"]
    F["W0"] = F["W1"] = F["W2"] = F["H1"] = F["H2"] = 1e4
    cheeks = st.get("cheeks", ("brick", "brick"))
    if back:
        F["HASBACK"], F["Z0"] = 1.0, back["z"]
        F["W0"] = back.get("half_width", 1e4)
        F["MBACK"] = MATS[back["of"]]
        F["SOOT"], F["SOOTR"] = back.get("soot", 1.0), back.get("soot_reach", 1.0)
    if front:
        F["Z2"], F["W2"], F["H2"], F["R2"] = front["z"], front["half_width"], front["height"], front.get("arch", 0.0)
        F["MFRONT"], F["BAND1"] = MATS[front["of"]], front.get("band", 0.0)
        F["MSURR"], F["BAND2"] = MATS[front.get("surround", front["of"])], front.get("band2", 0.0)
        F["MWALL"] = MATS[front.get("wall", front["of"])]
        if plate:
            F["Z1"], F["W1"], F["H1"], F["R1"] = plate["z"], plate["half_width"], plate["height"], plate.get("arch", 0.0)
            F["MPLATE"] = MATS[plate["of"]]
        else:                                            # no plate: the cheeks run from a plain reveal to the back
            F["Z1"], F["W1"] = front["z"] - front.get("reveal", 0.0), front["half_width"]
        F["MCHA"], F["MCHB"] = MATS[cheeks[0]], MATS[cheeks[1]]
    F["MFLOOR"] = MATS[st.get("floor", "brick")]
    F["MHEARTH"] = MATS[st.get("hearth", st.get("floor", "brick"))]
    if grate:
        F["BEDW"], F["BEDZ0"], F["BEDZ1"] = grate["half_width"], grate["back"], grate["front"]
    if st.get("bed"):                                    # (a firebox's floor: an oblong, not a grate)
        F["BEDW"], F["BEDZ0"], F["BEDZ1"] = st["bed"]
    F["BEDR"] = float(st.get("bed_r", 0.0))            # (a dish's floor: round)
    F["VBK"], F["VKR"], F["VX"] = (back or {}).get("corner", (0.0, 0.0, 0.0))   # (a room's corner behind: its walls' slopes, where)
    F["MBACKR"] = MATS[(back or {}).get("of_right", back["of"])] if back else 0.0      # (... and what its right wall is of)
    for i, (at, much, wide) in enumerate(st.get("lamps", ())):     # (a room's lamps: where, how much light up + or down -, their beam)
        for j, q in enumerate((*at, much, wide)):
            F["LMP" if i + j == 0 else f"LMP{5 * i + j}"] = float(q)
    F["TINT"], F["TINT_G"], F["TINT_B"] = st.get("tile", (0.2, 0.2, 0.2))
    F["BOUNCE"] = st.get("room", {}).get("bounce", 0.0)
    br = st.get("room", {}).get("bounce_reach", 0.0)        # (m: where the room's return is half; 0: everywhere alike)
    F["BREACH"] = 1.0 / (br * br) if br > 0.0 else 0.0
    F["NBOX"], F["NIN"] = len(pieces), nin
    if cpc:
        F["CARVED"], F["ZF"] = 1.0, front["z"] + cpc["shelf"]["depth"]
    if st.get("cast"):                                   # (a cast register grate: its front and plate are the casting)
        F["CARVED"] = 2.0
    if len(pieces) > nin:                                # (how far into the room what stands before the wall comes)
        F["ZF"] = max(F["ZF"], max(float(q[2]) + float(max(q[3:6])) for q in pieces[nin:]))
    F["FILL"] = st.get("room", {}).get("fill", 12.0)     # the room's own dim light on the place (x the scene's ambient)
    if grate and "grid" in grate:
        F["GRIDP"], F["GRIDW"], F["GRIDT"] = grate["grid"]["pitch"], grate["grid"]["bar"], grate["grid"]["depth"]
        F["GLOWH"], F["GLOWS"] = grate.get("glow", (0.02, 0.10))
    # the hearth and the floor in front, giving the fire's light back up: three patches of the hearth's slab and
    # three of the floor beyond it, each as bright as the fire's three places (taken at the middle and 0.17 m each
    # side, 0.28 m over the bed) light it, by the kernels' own law; x the style's hearth_bounce
    vl = []
    hb = st.get("room", {}).get("hearth_bounce", 0.0)
    if hb and front:
        w, z2 = front["half_width"], front["z"]
        alb = {"marble": 0.7, "quarry_tile": 0.15, "flagstone": 0.2, "slate": 0.04}.get(st.get("hearth", ""), 0.2)
        for px, pz, area, al in [(sx * 0.68 * w, z2 + 0.16, 0.68 * w * 0.30, alb) for sx in (-1.0, 0.0, 1.0)] \
                + [(sx * w, z2 + 0.60, w * 0.50, 0.3) for sx in (-1.0, 0.0, 1.0)]:
            sh = []
            for xj in (-0.17, 0.0, 0.17):
                dl = np.array([xj - px, 0.28 + drop, -pz])
                r2 = float(dl @ dl)
                sh.append(hb * al / math.pi * area * max((dl[1] / math.sqrt(r2) + 0.2) / 1.2, 0.0) * 0.0625 / (r2 + 0.0045))
            vl.append((px, -drop, pz, *sh))
    assert len(vl) <= MAXVL
    F["NVL"] = len(vl)
    block = np.zeros(FP_BOX + 8 * MAXBOX, np.float32)
    block[:len(_FP)] = [F[k] for k in _FP]
    if vl:
        block[FP_VL:FP_VL + 6 * len(vl)] = np.array(vl, np.float32).reshape(-1)
    if pieces:
        block[FP_BOX:FP_BOX + 8 * len(pieces)] = np.array(pieces, np.float32).reshape(-1)
    # what the pile rests on and against, besides the floor and the back (logpile's `planes`: a unit normal into
    # the hearth, and how far along it the wall stands)
    planes = []
    pile_back = back["z"] if back else None
    if grate:
        hw, r = grate["half_width"] - 0.004, grate["bar"]
        pile_back = grate["back"]
        planes = [(1.0, 0.0, 0.0, -hw), (-1.0, 0.0, 0.0, -hw), (0.0, 0.0, -1.0, -(grate["front"] - r - 0.002))]
    if dogs:
        # (until the pile has bodies that stay put: a level plane at the height of the fire-dogs' bars; and
        # the uprights stop a log rolling out)
        planes = [(0.0, 1.0, 0.0, float(dogs["top"])), (0.0, 0.0, -1.0, -(dogs["front"] - 0.002))]
    if "planes" in st:                                  # (a firebox's walls, a dish's rim, as the entry has them)
        planes = [tuple(float(v) for v in p) for p in st["planes"]]
    if "pile_back" in st:
        pile_back = float(st["pile_back"])
    air = st.get("air", {})
    return {"name": name, "kind": kind, "cam": tuple(st["view"]["cam"]), "view_h": st["view"]["height"],
            "floor_at": st["view"]["floor_at"], "block": block, "pile_back": pile_back,
            "closed": any(int(q[7]) % 10 in (7, 8) for q in pieces),
            "feed": st.get("feed"),
            "planes": planes, "foot": tuple(st["foot"]), "new_log": st["new_log"],
            "bed": (grate["half_width"], grate["back"], grate["front"]) if grate else (tuple(st["bed"]) if st.get("bed") else None),
            "across": bool(dogs),
            "draught": tuple(air.get("draught", (1.0, 0.0))),
            "tune": {**({"SMOKE_FLUE": float(air["flue"])} if "flue" in air else {}),
                     **({"PLUME": float(air["plume"])} if "plume" in air else {}),
                     **({"SMOKE_COOLX": float(air["thin_cool"])} if "thin_cool" in air else {})},
            "smoky": float(air.get("smoky", 1.0)), "wind": float(air.get("wind", 0.0)),
            "smoke_lit": float(air.get("smoke_lit", 1.0)), "smoke_spread": float(air.get("smoke_spread", 1.0)),
            "thin": float(air["smoke_thin"]) / TUNE["SMOKE_THIN"] if "smoke_thin" in air else 1.0,
            "shift": float(air.get("shift", 0.0)),
            "scale": float(st.get("fire", {}).get("scale", 1.0)),
            "slots": int(st.get("fire", {}).get("slots", MAX_LOGS)),
            **({"zoff": float(st["fire"]["z"])} if st.get("fire", {}).get("z") else {}),
            **({"open_front": True} if st.get("fire", {}).get("open_front") else {}),
            "gas": float(st.get("fire", {}).get("gas", 1.0)),
            "under_air": float(st.get("air", {}).get("under", 0.0)),   # (a grate: air up through its bars, lf_bed)
            "lift": 0.09 if drop > 0 else 0.0,           # (see fp_lights)
            "light": float(st.get("room", {}).get("light", 1.0)),
            "lift_max": float(st.get("room", {}).get("lift_max", SURR_LIFT_MAX)),
            "typical": float(st.get("room", {}).get("typical", SURR_TYPICAL)),
            "brightest": float(st.get("room", {}).get("brightest", SURR_BRIGHTEST))}


def fp_lights(logs: np.ndarray, fp: dict | None = None) -> tuple:
    """Where the fire's light is taken to come from, for a pile laid any way: three places along its top (and, for
    the embers, three along its foot), as the brick hearth's are for its own pile.  In a grate that stands off its
    hearth the three places are the flames' own middles, over the pile (fp["lift"]): from the hearth below and in
    front, that is what is seen of the fire over the logs and between the bars; places at the pile's top are
    hidden from it by the front log, and the hearth before a raised grate came out unlit (owner, 21 Dec: "why is
    there no light downwards").  The embers' three stay on the bed, which is the plane y = 0 wherever the logs
    are held (fire-dogs lift the logs, not the bed)."""
    lift = float(fp["lift"]) if fp else 0.0
    live = logs[logs[:, 7] > 0].astype(np.float64)
    ends = np.concatenate([live[:, 0:3], live[:, 0:3] + live[:, 6:7] * live[:, 3:6]])
    top = float((ends[:, 1] + np.tile(live[:, 7], 2)).max())
    low = float((ends[:, 1] - np.tile(live[:, 7], 2)).min())
    sx = min(max(0.57 * float(np.abs(ends[:, 0]).max()), 0.08), 0.30)
    low = min(low, 0.02)
    return ([(-sx, top + lift, 0.0), (0.0, top + 0.06 + lift, 0.0), (sx, top + lift, 0.0)],
            [(-0.6 * sx, low + 0.025, 0.0), (0.0, low + 0.03, 0.02), (0.6 * sx, low + 0.025, 0.0)])


def fire_sources(logs: np.ndarray, places: list) -> tuple:
    """The LIGHT_NCH places in the flames that light the scene, for this pile: three low among the logs (at the
    pile's own depth: the low flames show over and between the front logs, not before them, so those logs shadow
    the floor in front from them and their light comes out through the gaps), three over its top, one above them;
    across, the three places' own columns (`places`: the fuel's and the old scene lights').  -> (their middles,
    their radius as casters of shadow)."""
    live = logs[logs[:, 7] > 0].astype(np.float64)
    ends = np.concatenate([live[:, 0:3], live[:, 0:3] + live[:, 6:7] * live[:, 3:6]])
    r = np.tile(live[:, 7], 2)
    top, low = float((ends[:, 1] + r).max()), max(float((ends[:, 1] - r).min()), 0.0)
    zc, hz = 0.5 * float(ends[:, 2].max() + ends[:, 2].min()), 0.5 * float(ends[:, 2].max() - ends[:, 2].min())
    xc, sx = float(places[1][0]), 0.5 * float(places[2][0] - places[0][0])
    yl, yh, ya, zf = max(low + 0.6 * (top - low), 0.05), top + 0.06, top + 0.22, zc + SHADOW_FRONT * hz
    src = [(xc - sx, yl, zf), (xc, yl, zf), (xc + sx, yl, zf), (xc - sx, yh, zc), (xc, yh, zc), (xc + sx, yh, zc),
           (xc, ya, zc)]
    return src, min(max(SHADOW_SRC * sx, SHADOW_SRC_MIN), SHADOW_SRC_MAX)


def fp_coals(c: np.ndarray, fp: dict) -> np.ndarray:
    """The bed's lumps that lie inside a grate (elsewhere: all of them)."""
    if fp["bed"] is None:
        return c
    hw, z0, z1 = fp["bed"]
    return c[(np.abs(c[:, 0]) + 1.2 * c[:, 3] < hw) & (c[:, 2] - 1.2 * c[:, 3] > z0) & (c[:, 2] + 1.2 * c[:, 3] < z1)]


def fp_fit(pose: np.ndarray, fp: dict) -> np.ndarray:
    """A log about to go on, made to lie inside a grate: along it if it would not fit across."""
    g = np.asarray(pose, np.float64).copy()
    if fp["across"]:                                     # on fire-dogs a log goes across the two bars, like the rest
        c = g[0:3] + 0.5 * g[6] * g[3:6]
        t = 0.25 * math.atan2(g[5] * (1.0 if g[3] >= 0 else -1.0), max(abs(g[3]), 1e-6))
        w = np.array([math.cos(t), 0.0, math.sin(t)])
        c[0] = float(np.clip(c[0], -0.03, 0.03))
        c[2] = float(np.clip(c[2], 0.0, max(fire_box(fp)[4])))        # and on the fire's near side (on the far side it rolls off behind)
        g[0:3], g[3:6] = c - 0.5 * g[6] * w, w
        return g
    if fp["bed"] is None:
        return pose
    hw, z0, z1 = fp["bed"]
    L, r = float(g[6]), float(g[7])
    c = g[0:3] + 0.5 * L * g[3:6]
    w = g[3:6]
    if 0.5 * L * abs(w[2]) + r > 0.5 * (z1 - z0) - 0.01 or 0.5 * L * abs(w[0]) + r > hw - 0.005:
        w = np.array([1.0, 0.0, 0.0])
    c[0] = float(np.clip(c[0], -(hw - 0.5 * L * abs(w[0]) - 0.006), hw - 0.5 * L * abs(w[0]) - 0.006)) if 0.5 * L * abs(w[0]) < hw else 0.0
    zr = 0.5 * L * abs(w[2]) + r + 0.012
    c[2] = float(np.clip(c[2], z0 + zr, z1 - zr)) if z1 - z0 > 2 * zr else 0.5 * (z0 + z1)
    g[0:3], g[3:6] = c - 0.5 * L * w, w
    return g


def build_pile(seed: int, style: str = DEFAULT_STYLE) -> np.ndarray:
    """The logs as a style lays them (FIREPLACES[style]["logs"]), [n, 8] = one end (3), unit axis (3), length,
    radius.  The seed makes each lay its own (LAY_VARY: no two fires are laid alike: each log its own thickness and
    length, turned and shifted, the ones lying on the others more than the ones in the bed, and those in a basket
    less than those on an open hearth, where there is room) and may mirror the pile.  The pile's own physics then
    brings them to rest (setup)."""
    st = FIREPLACES[style]
    rng = np.random.default_rng(seed)
    v = LAY_VARY
    j = lambda s: float(rng.uniform(-s, s)) if s else 0.0  # noqa: E731
    gr = st.get("grate")
    tight = gr is not None

    def yaw(deg, pitch=0.0):
        a, b = math.radians(deg), math.radians(pitch)
        return (math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b))

    logs = []   # centre, axis, half length, radius
    rmax = max(lg[5] for lg in st["logs"])
    for (x, jx), y, (z, jz), way, (hl, jh), r in st["logs"]:
        up = y > 1.5 * r                                 # it lies on the others, not in the bed
        rs = 1.0 + v * float(rng.uniform(-0.15, 0.15))   # its own thickness
        hl2 = (hl + j(jh)) * (1.0 + v * float(rng.uniform(-0.14, 0.08)))
        kx = 1.0 + v * ((2.0 if up else 1.0) if tight else (3.0 if up else 2.0))
        kz = 1.0 + v * (3.0 if up else 1.0)
        ky = 1.0 + v * ((1.5 if up else 0.8) if tight else (2.0 if up else 1.5))
        # (a thicker one in the bed lies that much higher; one on the others is let down onto them)
        c = [x + j(jx * kx), y + 0.16 * v * rmax if up else r * rs, z + j(jz * kz)]
        if way[0] == "yaw":
            w = yaw(way[1] + j(way[2] * ky), way[3] + (j((4.0 if tight else 6.0) * v) if up else 0.0))
        else:                                            # a leaning one: turned a little, and more or less upright
            a0 = math.radians(j(9.0 * v))
            ax = _unit(way[1])
            w = _unit((ax[0] * math.cos(a0) - ax[2] * math.sin(a0), ax[1] * (1.0 + j(0.15 * v)),
                       ax[0] * math.sin(a0) + ax[2] * math.cos(a0)))
        if tight:                                        # a basket: none longer than it, none through its sides
            hw = float(gr["half_width"])
            hl2 = min(hl2, hw - 0.012)
            lim = max(hw - hl2 * abs(w[0]) - 0.006, 0.0)
            c[0] = min(max(c[0], -lim), lim)
        logs.append((tuple(c), w, hl2, r * rs))
    mirror = -1.0 if st.get("mirror") and rng.uniform() < 0.5 else 1.0
    out = np.zeros((len(logs), 8), np.float32)
    big = float(st.get("fire", {}).get("logs", 1.0))     # (a bigger place's lay: the same pile, that much bigger)
    for i, (c, w, hl, r) in enumerate(logs):
        c, w = np.array(c, np.float64), _unit(w)
        if big != 1.0:
            c, hl, r = c * big, hl * big, r * big
        c[0] *= mirror
        w[0] *= mirror
        out[i, 0:3] = c - w * hl
        out[i, 3:6] = w
        out[i, 6] = 2.0 * hl
        out[i, 7] = r
    return out
# ------------------------------------------------------------------ the fireplace (style): end


def _pinned(cp, like) -> np.ndarray:
    """A host array the shape and type of the GPU array `like`, in page-locked memory: like.get(out=it,
    blocking=False) copies into it behind the GPU's other work, and nothing waits."""
    return np.frombuffer(cp.cuda.alloc_pinned_memory(like.nbytes), like.dtype, like.size).reshape(like.shape)


def _pile_sdf(logs: np.ndarray, p: np.ndarray) -> np.ndarray:
    """The pile's signed distance at points p [..., 3] (the same formula as log_sdf in the kernels)."""
    d = np.full(p.shape[:-1], 1e9)
    for g in logs.astype(np.float64):
        pa = p - g[0:3]
        s = pa @ g[3:6]
        pr = pa - s[..., None] * g[3:6]
        dx = np.linalg.norm(pr, axis=-1) - g[7]
        dy = np.abs(s - 0.5 * g[6]) - 0.5 * g[6]
        d = np.minimum(d, np.minimum(np.maximum(dx, dy), 0.0) + np.hypot(np.maximum(dx, 0.0), np.maximum(dy, 0.0)))
    return d


# ------------------------------------------------------------------ the fuel's host side
def _log_frame(G: np.ndarray):
    """A log's own frame, as log_frame in the kernels."""
    w = np.asarray(G[3:6], np.float64)
    c0 = np.array([0.0, -0.6, -0.8])
    e1 = _unit(w * (c0 @ w) - c0)
    return e1, np.cross(w, e1)


def _patch_points(G: np.ndarray):
    """Where a log's fuel patches are, and the way they face: [NV, NU, 3] each."""
    e1, e2 = _log_frame(G)
    ang = ((np.arange(NV) + 0.5) / NV - 0.5) * 2.0 * np.pi
    n = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2
    sx = (np.arange(NU) + 0.5) / NU * float(G[6])
    pts = np.asarray(G[0:3], np.float64) + sx[None, :, None] * np.asarray(G[3:6], np.float64) + float(G[7]) * n[:, None, :]
    return pts, np.broadcast_to(n[:, None, :], pts.shape)


def _sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def first_fuel(logs: np.ndarray, rng, foot_r: tuple = (0.32, 0.19)) -> tuple:
    """An established fire's fuel: every log part burnt (the bottom ones longest), hot and charred towards the
    middle of the pile, bark still on the outer ends.  -> FA, FB, FC [MAX_LOGS, NV, NU, 4], LX [MAX_LOGS, 4], bed."""
    left = np.clip(np.array((0.72, 0.78, 0.90, 0.86, 0.97, 1.0)) + LAY_VARY * rng.uniform(-0.10, 0.05, 6), 0.55, 1.0)
    hx, hz = (LAY_VARY * float(rng.uniform(-0.07, 0.07)), LAY_VARY * float(rng.uniform(-0.03, 0.03)))   # the fire's heart
    A = np.zeros((len(logs), NV, NU, 4), np.float32)
    B = np.zeros_like(A)
    C = np.zeros_like(A)
    C[..., 3] = 1.0
    LX = np.zeros((len(logs), 4), np.float32)
    for j in range(len(logs)):
        G = logs[j]
        if G[7] <= 0:
            continue
        pts, n = _patch_points(G)
        nz = np.kron(rng.uniform(size=(NV // 4, NU // 4)), np.ones((4, 4)))
        nz = (nz + np.roll(nz, 2, 0) + np.roll(nz, 2, 1) + np.roll(nz, (2, 2), (0, 1))) * 0.25
        bf = np.clip(1.0 - _sstep(0.17, 0.42, np.hypot(pts[..., 0] - hx, 1.25 * (pts[..., 2] - hz))) + 0.3 * (nz - 0.5), 0.0, 1.0)
        bf = bf * _sstep(0.0, 0.25, bf)
        low = bf * _sstep(0.35, -0.5, n[..., 1])       # the faces that look down into the embers
        A[j, ..., 0] = 0.04 + 0.42 * bf + 0.14 * low
        A[j, ..., 1] = left[j] - 0.14 * bf
        A[j, ..., 2] = 0.008 + 0.10 * bf + 0.04 * low
        B[j, ..., 0] = bf
        B[j, ..., 1] = 0.3 * bf + 0.4 * low
        B[j, ..., 2] = 0.4 * bf * _sstep(0.0, 0.6, n[..., 1])
        C[j, ..., 0] = 0.5 * bf
        C[j, ..., 2] = 0.3
        LX[j, 0] = G[7] / float((A[j, ..., 1] + A[j, ..., 2]).mean())
        LX[j, 1] = 1.0
    x = BED[0] + (np.arange(BW) + 0.5) / BW * BED[2]
    z = BED[1] + (np.arange(BD) + 0.5) / BD * BED[3]
    foot = 1.0 - _sstep(0.55, 1.05, np.hypot(x[None, :] / foot_r[0], (z[:, None] + 0.01) / foot_r[1]))
    deep = foot * (0.85 + 0.6 * rng.uniform(size=foot.shape))       # a deep bed of embers under and between the logs
    bed = np.stack([0.62 * foot, 1.25 * deep, 0.12 + 0.1 * (1.0 - foot), 0.55 * foot], -1).astype(np.float32)
    return A, B, C, LX, bed


def coal_sites(rng) -> np.ndarray:
    """Where a lump of ember can lie in the bed, three layers deep: [n, 7] = x, z, size (0..1), layer, lean,
    its stretch across and up."""
    out = []
    for layer, (nx, nz, sx, sz) in enumerate(((15, 9, 0.335, 0.205), (12, 7, 0.27, 0.16), (9, 5, 0.19, 0.11))):
        for iz in range(nz):
            for ix in range(nx):
                x = ((ix + 0.5 + rng.uniform(-0.42, 0.42)) / nx * 2.0 - 1.0) * sx
                z = ((iz + 0.5 + rng.uniform(-0.42, 0.42)) / nz * 2.0 - 1.0) * sz - 0.01
                out.append((x, z, float(rng.uniform()), layer, float(rng.uniform(-1, 1)),
                            float(rng.uniform(0.8, 1.35)), float(rng.uniform(0.7, 1.2))))
    return np.array(out, np.float64)


def lay_coals(sites: np.ndarray, bed: np.ndarray, logs: np.ndarray) -> np.ndarray:
    """The lumps there are now: as big as the bed has char where each lies (bed [BD, BW, 4]); a second layer
    where it is deep; none inside a log.  -> [n, 8] = x, y, z, size, 1 / stretch across, 1 / stretch up, 0, 0."""
    bx = np.clip(((sites[:, 0] - BED[0]) / BED[2] * BW).astype(int), 0, BW - 1)
    bz = np.clip(((sites[:, 1] - BED[1]) / BED[3] * BD).astype(int), 0, BD - 1)
    ch = bed[bz, bx, 1]
    lay = sites[:, 3]
    r = (0.013 + 0.014 * sites[:, 2]) * _sstep(0.06 + 0.42 * lay, 0.6 + 0.42 * lay, ch)
    y = 0.027 * lay + 0.66 * r
    c = np.stack([sites[:, 0], y, sites[:, 1], r, 1.0 / sites[:, 5], 1.0 / sites[:, 6], 0 * r, 0 * r], -1)
    live = logs[logs[:, 7] > 0]
    ok = (r > 0.0075) & (_pile_sdf(live, c[:, 0:3]) > -0.25 * r if len(live) else True)
    return c[ok][:MAXCO].astype(np.float32)


class LogFire(HdrSource, Source):
    name = "log_fire"
    label = "Log fire"
    description = "A hearth fire: simulated flames over a pile of logs, with embers, sparks and its own light."
    # It measures its own cost and fits its physics steps to the card (_fit_hz), so the renderer does not shrink
    # its picture by the calibration table as well (sessions.fit_scene): 1920 x 1080 for 4K on any card.
    fits_itself = True
    heavy = True            # fire to fire goes behind a cover: two simulations at once stutter (layers.DarkSwitchLayer)
    entrance = "false-painting"

    params = {
        "style": _enum(tuple(FIREPLACES), DEFAULT_STYLE, "Fireplace", hidden=True),    # (each is a scene of its own)
        "fire_size": num(0.0, 1.0, 0.5, "Fire size", tier="regional", basic=True),
        "draught": num(0.0, 1.0, 0.15, "Draught", tier="regional"),
        "crackle": num(0.0, 1.0, 0.4, "Sparks", tier="regional", basic=True),
        "embers": num(0.0, 1.0, 0.6, "Ember glow", tier="regional"),
        "warmth": num(0.0, 1.0, 0.5, "Warmth", tier="regional"),
        "exposure": num(0.2, 3.0, 1.0, "Exposure", tier="regional"),
        "bloom": num(0.0, 1.0, 0.5, "Glow", tier="regional"),
        "haze": num(0.0, 1.0, 0.5, "Heat haze", tier="regional"),
        "surround": num(0.0, 1.0, 0.6, "Hearth light", tier="regional"),
        # (the same fireplace and camera, more or less of it in the frame: 1 = as each fireplace is framed)
        "zoom": num(0.6, 2.0, 1.0, "Zoom", step=0.05, tier="regional"),
        # (the fireplace higher or lower in the frame, as a share of the frame's height: 0 = as it is framed)
        "vshift": num(-0.4, 0.4, 0.0, "Vertical shift (+ = up)", step=0.01, tier="regional"),
        **{k: num(lo, hi, TUNE[c], label, tier="regional") for k, (c, lo, hi, label) in KNOBS.items()},
        "burn_speed": num(0.0, 240.0, 1.0, "Burn speed (1 = real time)", step=0.5, tier="regional"),
        "add_log": _button("Put a log on"),
        **standard_scene_params(palette=None, render_scale=0.5),
        # (-1: a new lay of logs, a new bed and new flames every time it is lit; a number: that fire again)
        "seed": num(-1, 2**31 - 1, -1, "Seed (-1 = a new lay every time)", tier="structural", integer=True),
    }

    for _n in KNOBS:
        params[_n]["x-ui"]["group"] = "Calibration/Other"
    for _g, _names in GROUPS.items():
        for _n in _names:
            if _n in params:
                params[_n]["x-ui"]["group"] = _g

    # ------------------------------------------------------------------ setup
    def update(self, params: dict) -> None:
        """Put a log on: one update() with it true is one press (_fuel_tick puts the log on when there is a place for
        it); the settings themselves never hold it."""
        self.add_req = self.add_req or params.get("add_log") is True
        super().update({**params, "add_log": False})

    def setup(self, ctx, params: dict) -> None:
        params = {**params, "add_log": False}            # (a fire is never lit with a press)
        super().setup(ctx, params)
        cp = ctx.cp
        f32 = cp.float32
        self.w, self.h = internal_size(ctx, float(params["render_scale"]))
        w, h = self.w, self.h
        seed = int(params["seed"])
        screen = getattr(ctx, "screen", None)
        laid = None
        if seed < 0:                                 # a new fire every time it is lit (owner, 22 Dec)
            seed = secrets.randbits(30)
            ready = _LAID.get(fireplace(params.get("style", DEFAULT_STYLE))["name"])
            if ready:                                # (one laid beforehand: _lay_ahead)
                seed, laid = ready.pop()
            _lay_ahead()
        elif screen:                                 # two TVs in one room: each its own pile and its own flames
            seed = (seed + zlib.crc32(str(screen).encode())) % (1 << 30)
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        # the wind's gusts (_advance): their own draws, so a place with no wind draws exactly as before
        self.wrng = np.random.default_rng(seed + 7919)
        self.wou = [float(self.wrng.standard_normal()) * WIND_GUST * math.sqrt(sh) for _tau, sh in WIND_OU]
        self.windx = 0.0
        # The wind's direction, round the compass (0: across the picture to the right; pi/2: away from you).  It
        # wanders: over a couple of minutes it swings through a still spell (blowing at you or away, the flames
        # stand up) to the other side (owner, 22 Dec: "it can't always blow in one direction. looks unnatural").
        self.wdir = float(self.wrng.uniform(0.0, 2.0 * math.pi))
        fp = self.fp = fireplace(params.get("style", DEFAULT_STYLE))     # the fireplace (style): the place, its framing
        # Zoom: the same camera, a narrower or wider view (so much less or more height seen at the fire); the floor
        # stays where it is in the frame.
        self.zoom = min(max(float(params.get("zoom", 1.0) or 1.0), 0.6), 2.0)
        self.vshift = min(max(float(params.get("vshift", 0.0) or 0.0), -0.4), 0.4)
        if self.zoom != 1.0 or self.vshift != 0.0:
            # (floor_at is metres of view below the floor line: scaled with the view, so the floor keeps its
            # place in the frame under a zoom; the shift is a share of the frame's height)
            vh = fp["view_h"] / self.zoom
            fp = self.fp = dict(fp, view_h=vh, floor_at=fp["floor_at"] / self.zoom + self.vshift * vh)
        CAM, VIEW_H, FLOOR_AT = fp["cam"], fp["view_h"], fp["floor_at"]  # (its own, from here to the end of setup)
        self.box, self.nslot = fire_box(fp), fp["slots"]
        DOM_W, DOM_H, X0, CELL, ZL = self.box             # (the fireplace's own gas box: fire_box)
        MAX_LOGS = self.nslot                            # (the fireplace's own places for logs)
        mod = raw_module(_src_for(*_build_of(fp)), _CC_OPTS)
        self.k = {n: mod.get_function(n) for n in _KERNELS}
        tab = np.frombuffer(_scan_table(ctx, _scans_for(fp)).tobytes(), np.uint8)
        cp.ndarray(tab.shape, cp.uint8, mod.get_global("SCN")).set(tab)
        if fp["kind"]:                                   # (any place but the brick hearth: its own pre-pass)
            self.k["lf_gbuf"] = mod.get_function("lf_gbuf_fp")
            self.k["lf_gbuf_r"] = mod.get_function("lf_gbuf_fp_r")
            self.k["lf_gbuf_q"] = mod.get_function("lf_gbuf_fp_q")
        self.mirror = mirrored(getattr(ctx, "screen", None))
        if self.mirror:
            mm = raw_module(_mirror_src(), _CC_OPTS)
            self.k.update({n: mm.get_function(n) for n in ("lf_up2", "lf_fin2", "lf_fin")})
        _build_ahead(ctx)                                # (the other fireplaces' kernels, in the background)

        self.va = cp.zeros((NL * VH, VW, 2), f32)
        self.vb = cp.zeros((NL * VH, VW, 2), f32)
        self.pa = cp.zeros((NL * VH, VW), f32)
        self.pb = cp.zeros((NL * VH, VW), f32)
        self.dv = cp.zeros((NL * VH, VW), f32)
        self.pc = cp.zeros(NL * (VH // 8) * (VW // 8), f32)      # the pressure's long wavelengths (lf_coarse)
        self.dmap = cp.ones(DMW * DMH, f32)              # the fire's depth, in sheets (lf_depth)
        self.rturb = cp.zeros((NL * VH, VW, 2), f32)                                  # the room air's swirl (lf_rturb)
        self.pw = [cp.zeros((NL * VH, VW), f32), cp.zeros((NL * VH, VW), f32)]     # the plume's warmth (lf_smoke)
        air = np.zeros((NL * GH, GW, 4), np.float32)
        air[..., 1] = 1.0
        self.s = [cp.asarray(air.astype(np.float16)) for _ in range(3)]      # (h4 in the kernels)
        self.q = cp.zeros((NL * GH, GW, 2), f32)
        self.m = [cp.zeros((NL * VH, VW, 2), f32), cp.zeros((NL * VH, VW, 2), f32)]   # smoke: dark, pale
        self.mu = cp.zeros((NL * GH, GW, 2), f32)                                     # ... as drawn
        self.geo = cp.zeros((NL * GH, GW, 2), f32)
        self.gsm = cp.zeros((NL * GH, GW, 4), f32)       # smoke, steam, the surface's heat, its glow (lf_src)
        f16 = cp.float16                                 # (h4 in the kernels)
        self.E = cp.zeros((NL * EH, EW, 4), f16)
        self.E0 = cp.zeros((NL * EH, EW, 4), f16)        # before the shutter
        self.smk = cp.zeros((NL * GH // 8, GW // 32), cp.uint8)      # a block of the drawn smoke has some to show (lf_smup)
        self.smd = cp.zeros((NL * GH // 8, GW // 32), cp.uint8)      # ... or the next one has (lf_dil; lf_comp reads it)
        self.hacc = cp.zeros((NL * EH // 8 * (EW // 32), 2), f32)    # a block's light, whole and as drawn (lf_emit; lf_chain: hsum)
        self.hsum = cp.zeros(2, f32)
        self.osum = cp.zeros(2, f32)                                 # the light seen, and hidden by a closed fire's body (lf_pre; lf_chain)
        self.elit = cp.zeros((NL * EH // 8, EW // 32), cp.uint8)     # a block of the emission glows (lf_shut, lf_sparks)
        self.edil = cp.zeros((NL * EH // 8, EW // 32), cp.uint8)     # ... or the next one does (lf_dil; lf_comp reads it)
        self.zdil = cp.zeros((NL * EH // 8, EW // 32), cp.uint8)     # a block or the next is not all nought (lf_pre reads it)
        self.enear = cp.zeros((NL * EH // 8, EW // 32), cp.uint8)    # light within the shutter's reach of a block (lf_near)
        # a block of the emission is all nought, now [0] and a frame ago [1]: before the shutter (ez), after it (xz)
        self.ez = [cp.zeros((NL * EH // 8, EW // 32), cp.uint8) for _ in range(2)]
        self.xz = [cp.zeros((NL * EH // 8, EW // 32), cp.uint8) for _ in range(2)]
        self.g0 = cp.zeros((h, w, 4), f16)
        self.g1 = cp.zeros((h, w, 4), f16)
        self.g2 = cp.zeros((h, w, 4), f16)
        self.g3 = cp.zeros((h, w, 4), f16)
        self.g4 = cp.zeros((h, w, 4), f16)
        self.g5 = cp.zeros((h, w, 4), f16)               # (g1's fellow: the light of four more places in the flames)
        self.g6 = cp.zeros((h, w, 2), cp.uint32)         # (how each pixel's surface faces, its polish: pk6)
        self.gback = [cp.zeros((h, w, 4), f16) for _ in range(6)] + [cp.zeros((h, w, 2), cp.uint32)]     # the picture's pre-pass, being re-traced
        self.buf = cp.zeros((h, w, 4), cp.uint8)
        self.mip, sz = [], []
        bw, bh = max(8, w // 4), max(8, h // 4)
        for _ in range(LEVELS):
            self.mip.append(cp.zeros((bh, bw, 4), f32))
            sz += [bw, bh]
            bw, bh = max(2, bw // 2), max(2, bh // 2)
        self.mip_sz = sz
        self.sz = cp.asarray(np.array(sz, np.int32))
        # (live shadows: phi[24..99] their sources, and from phi[116] their map, a cell 4 half floats: the kernels' LV_*)
        self.lv_ws, self.lv_hs = (w + SHADOW_LIVE_PX - 1) // SHADOW_LIVE_PX, (h + SHADOW_LIVE_PX - 1) // SHADOW_LIVE_PX
        self.lv_n = self.lv_ws * self.lv_hs
        self.lv_s0 = cp.zeros((self.lv_n, 4), f32)                       # a cell's spot and what it is (lf_lv0)
        self.lv_mk = cp.zeros((self.lv_n, 4), cp.uint32)                 # ... and what can come between it and the flames
        self.lv_ld = cp.zeros((self.lv_n, 8), f16)                       # ... its baked light of the seven places
        self.lv_li = cp.zeros((self.lv_n, 4), f16)                       # ... and what of that is not the flames' own
        self.gi_ac = cp.zeros((3 * self.lv_n, 4), f32)                   # the bounce light: as gathered so far (lf_gi0)
        self.gi_T = cp.zeros((3 * self.lv_n, 4), f16)                    # ... evened, for the flames' left, middle, right (lf_gi1)
        self.gi_o = cp.zeros((self.lv_n + self.lv_ws + 1, 4), f16)       # ... and as the flames are now (lf_gi2)
        self.gi_n, self.gi_row = 0, 0
        self.lv_dirty, self.lv_f, self.lv_at, self.lv_ph, self.lv_box = True, 0, -99, 0, None
        self.phi = cp.zeros((116 + (self.lv_n + 1) // 2 + 1, 4), f32)    # the fire's light: [0..2] the fuel's three spots, [3] the embers' level, [4..6] + [12..15] the scene's seven places ([16..23]: lf_chain)
        self.sp = cp.zeros((NSPK, 8), f32)
        # (phi[8] the lift of what the fire lights (lf_meter); [9], [10] what it goes by: SURR_*)
        self.phi[9] = cp.asarray(np.array([fp.get("typical", SURR_TYPICAL), fp.get("brightest", SURR_BRIGHTEST), 0.0 if not fp["kind"] else 1.0 / SURR_KNEE,
                                           fp.get("lift_max", SURR_LIFT_MAX)], np.float32))     # (the brick hearth: an even lift)
        self.phi[10] = cp.asarray(np.array([LIGHT_EASE_S / SURR_ADAPT_S, SURR_LIFT_START, SURR_LIGHT_REF, SURR_FOLLOW], np.float32))
        self.P = cp.zeros(P_LEN, f32)
        self.Ph = np.zeros(P_LEN, np.float32)
        self.lut = cp.zeros((LUT_N, 4), f32)
        self.lut_key = None

        # the camera: a long lens from across the room, raised and shifted so the hearth floor shows
        asp = ctx.width / ctx.height
        tanh = max(0.5 * VIEW_H / CAM[2], 0.6 / CAM[2] / asp / self.zoom)   # (the least width seen: zoomed with it)
        shift = (-FLOOR_AT + tanh * CAM[2] - CAM[1]) / CAM[2]
        self.proj = (tanh, asp, shift)
        self.cam = (asp, tanh, shift)
        Ph = self.Ph
        for l in range(NL):
            t = CAM[2] - ZL[l]
            Ph[P_IDX["AX0"] + l] = t * 2.0 * tanh * asp / DOM_W * EW
            Ph[P_IDX["BX0"] + l] = (CAM[0] - t * tanh * asp - X0) / DOM_W * EW
            Ph[P_IDX["AY0"] + l] = 2.0 * t * tanh / DOM_H * EH
            Ph[P_IDX["BY0"] + l] = EH * (1.0 - (CAM[1] + t * (tanh + shift)) / DOM_H)

        # The pile is rigid bodies (plugins/_lib/logpile.py): laid as a person lays a fire, each log lowered onto
        # the last and left to find its rest, and from then on whatever the fire does to it (a log thins, one is
        # spent and gone, a new one goes on) the rest sink, tip, roll and come to rest as wood does.
        if getattr(self, "pile", None) is not None:      # a change of fireplace sets up again: the old pile's process goes
            self.pile.close()
        # (in a process of its own: see logpile.py; the planes are a grate's sides and bars, the fire-dogs' height)
        self.pile = _lay_pile(fp, seed, laid)
        logs = self.pile.poses().astype(np.float32)      # every slot, the empty ones with no radius
        self.logs_h = logs
        self.logs = cp.asarray(logs.reshape(-1))
        nl = np.int32(MAX_LOGS)
        m = -1.0 if logs[3, 3] < 0 else 1.0            # the leaning log's side: the fire sits a little off it
        places = [(-0.15, 0.21, 0.0), (0.0, 0.27, 0.0), (0.15, 0.21, 0.0)]
        embers = [(-0.09, 0.025, 0.0), (0.0, 0.03, 0.02), (0.09, 0.025, 0.0)]
        if fp["kind"]:                                   # (another place's pile is another shape: from the pile itself)
            places, embers = fp_lights(logs, fp)
        for _ in range(12):
            self.rng.normal(0.0, 0.045, 3)               # (drawn as they were for the three places' points: the same fire)
        src, rsh = fire_sources(logs, places)
        # (the places' radius as casters of shadow, handed over negative: the pre-pass bakes no shadow of theirs, lf_lv1 has them)
        # (and after them: the bed's light under a grate's bars x this; the embers' radius as casters of shadow)
        lights = [*src, *embers, (-rsh if SHADOW_LIVE > 0 else rsh, (LIGHT_SRC * rsh) ** 2, SHADOW_LEVEL.get(fp["name"], 1.0)),
                  (SHADOW_UNDER_GLOW, SHADOW_EMBER_R, 0.0)]
        for c, (px, py, pz) in enumerate(src):           # (where on the screen each is: lf_chain)
            t = CAM[2] - pz
            self.phi[16 + c] = cp.asarray(np.array([((px - CAM[0]) / (t * tanh * asp) + 1.0) * 0.5,
                                                    (1.0 - ((py - CAM[1]) / t - shift) / tanh) * 0.5, 0.0, 0.0], np.float32))
        self.phi[23] = cp.asarray(np.array([(SHADOW_SHARE * 0.25 * (src[2][0] - src[0][0]) / (CAM[2] * tanh)) ** 2, SHADOW_SWING,
                                            LIGHT_EASE_S / SHADOW_SWING_S, 0.0], np.float32))
        for c, (px, py, pz) in enumerate(places):
            t = CAM[2] - pz
            Ph[P_IDX["CU0"] + 2 * c] = ((px - CAM[0]) / (t * tanh * asp) + 1.0) * 0.5
            Ph[P_IDX["CV0"] + 2 * c] = (1.0 - ((py - CAM[1]) / t - shift) / tanh) * 0.5
        self.lights = cp.asarray(np.array(lights, np.float32).reshape(-1))
        self._view_pts = ([tuple(map(float, q)) for q in src], [tuple(map(float, q)) for q in places])   # (_review)
        camp = np.array([*CAM, tanh, asp, shift, float(seed % 9973), 0.0, *fp["block"]], np.float32)
        # (a pixel's size at the fire, m: the materials' finest grain goes by it.  The picture's own here; the detail
        # layer's trace at the output's size has the output's)
        self.pxm = 2.0 * tanh * CAM[2] / h
        camp[FP_AT + FP_PXM] = self.pxm
        self.camp = cp.asarray(camp)
        self.det = self.det_q = self.det_job = None      # the detail layer: _detail_begin
        self.det_k = 0.0
        # (the same, with which logs a box draws in [7]: _trace's `keep`)
        self.camp_keep, self.keep_set, self.live_fast = self.camp.copy(), 0, False
        # the fuel: every log's surface map, the bed's, and the pile as it is to come to rest
        fa, fb, fc, lx, bed = first_fuel(logs, self.rng, fp["foot"])
        if fp.get("gas", 1.0) < 1.0:                     # (a place with less gas starts as it will settle: no first blaze)
            fb[..., 0] *= fp["gas"]; fc[..., 0] *= fp["gas"]
        self.fA = cp.asarray(fa.reshape(-1, 4))
        self.fA1 = cp.asarray(fa.reshape(-1, 4))
        self.fB = cp.asarray(fb.reshape(-1, 4))
        self.fC = cp.asarray(fc.reshape(-1, 4))
        self.lx_h = lx
        self.lx = cp.asarray(lx.reshape(-1))
        self.bed = cp.asarray(bed)
        self.bed1 = cp.asarray(bed)
        self.fsum = cp.zeros((MAX_LOGS + 1) * 16, f32)
        self.fsum_h = np.zeros((MAX_LOGS + 1, 16), np.float32)
        # each patch's stage and its block of char (lf_fuel's D); the bed's in-tray (BED_H); the logs' shape as
        # lf_fsum last read it (FS2 numbers a log)
        d0 = np.zeros((MAX_LOGS * NV * NU, 4), np.float32)
        d0[:, 1] = 1.0
        self.fD = cp.asarray(d0)
        self.bin = cp.zeros(2 * BW * BD + 2 * MAX_LOGS, f32)     # (this fireplace's own places: the kernels' MAX_LOGS)
        self.fsum2 = cp.zeros(MAX_LOGS * FS2, f32)
        self.fs2_pin = _pinned(cp, self.fsum2)           # (read a frame behind, as fs_pin: see _advance)
        self.fs2_pin[...] = 0.0
        self.shape_h = np.zeros((MAX_LOGS, FS2), np.float32)
        self.shape_dirty = False                         # a log's surface has moved since the picture was traced
        self.shape_mark = True                           # the next lf_fsum notes where each patch's stands
        self.knock: set = set()                          # logs just broken, cut or jolted: their loose char falls
        self.bed_whole = 0.0                             # char put in the bed in whole pieces, cm3 (the books)
        self.ls_h = np.zeros((MAX_LOGS, 8), np.float32)  # each log's shape block (the kernels' LS: see log_hit_prof)
        self.ls = cp.zeros(MAX_LOGS * 8, f32)
        self._ls_push()
        self.breadth = self._breadth(logs, [j for j in range(len(logs)) if logs[j, 7] > 0]) or TUNE["F_DREF"]
        # The fuel's read-backs never wait for the GPU: copied into page-locked memory behind the frame that asks,
        # and read when they have arrived, a frame on (fs_ev: a copy on its way); bed_h is the bed as last read.
        self.fs_pin, self.fa_pin, self.bed_pin = _pinned(cp, self.fsum), _pinned(cp, self.fA), _pinned(cp, self.bed)
        self.fs_ev = None
        self.bed_h = np.array(bed)
        self.cur = logs.astype(np.float64)               # the pile as last handed to a trace
        self.tgt = logs.astype(np.float64)               # ... and as it is now (the rigid bodies' own poses)
        self.pending = [False] * MAX_LOGS                # a new log not yet in the picture
        self.rt = None                                   # a re-trace under way
        self.rt_fuel_t = 0.0
        self.fuel_t = 0.0                                # the fuel's clock, s
        self.wood_full = float(sum(lx[j, 0] ** 2 * logs[j, 6] for j in range(MAX_LOGS)))
        self.last_add = 0.0
        self.drop_j = -1
        self.last_kindle = -1e9
        self.rt_rough = False
        self.rt_ns = 4
        self.cracks_G = None
        self.crack_job = None
        self.add_req = False
        self.split_t = np.full(MAX_LOGS, -1e9)           # when each log last broke in two (the fuel's clock)
        self.fade = getattr(self, "fade", 1.0)   # 1 = shown; a change of fireplace takes it to 0 and back
        self.crumble = {}                       # spent pieces on their way into the bed: slot -> [age, radius]
        # The stream's own frame time.  The stream's rate where the renderer gives it; else the shortest a render has
        # asked for.  (Learnt only, a fire laid while the scene was held to every second frame took the held time
        # for its own and never saw that it was held: a change of fireplace stuck at 30 fps, 21 Dec.)
        self.dt_frame = 1.0 / ctx.fps if getattr(ctx, "fps", 0) else None   # the stream's own
        self.flame_now = 0.0                             # the gas the logs are giving off, smoothed ...
        self.flame_peak = 1e-6                           # ... and what a full pile burning well gives (as it was laid)
        self.flame_level = 1.0
        self.why_add = ""
        self.tick_t = None
        self.jet_cand: list = []
        self.emb_level = 1.0
        self.sites = coal_sites(self.rng)
        self.coals = cp.zeros(MAXCO * 8, f32)
        self.ncoal = 0
        self._lay_coals(logs)
        # What the pre-pass costs on this card in this fireplace, by height up the picture, a sample a pixel:
        # rt_lat, a band's fixed part, and rt_row, a row's (ms).  This first whole trace is timed for them (8 rows
        # at each height, then the whole of it), and every band of a re-trace after it keeps them current.
        # own_ms: what a render costs without those bands (a peak, let down slowly, as the renderer keeps its own).
        # With the pile in this process (the tools that need the same fire every run) it goes by the count as before.
        self.rt_timed = type(self.pile).__name__ != "Pile"
        self.rt_ev, self.fr_ev, self.fr_now, self.own_ms, self.rt_band_at = [], [], None, None, -9
        self.fr_cost = []                                # (steps, ms) of the last renders: _fit_hz
        self.live_until = {}
        self.live_job = None
        self.live_at = -9
        nseg = -(-h // RT_SEG)
        self.rt_lat, self.rt_row = np.zeros(nseg), np.zeros(nseg)
        if self.rt_timed:
            self._trace(self.gback, self.logs, 0, min(RT_MIN_ROWS, h))
            for y0 in range(0, h, RT_SEG):
                self._time_trace(self.gback, self.logs, y0, min(RT_MIN_ROWS, h - y0), 4)
            for y0 in range(0, h, RT_SEG):
                self._time_trace(self.gback, self.logs, y0, min(RT_SEG, h - y0), 4)
            self.rt_ev[-1][1].synchronize()
            t = [self.ctx.cp.cuda.get_elapsed_time(e[0], e[1]) / e[4] for e in self.rt_ev]
            for g in range(nseg):
                n, t8, tn = min(RT_SEG, h - g * RT_SEG), t[g], t[nseg + g]
                row = max(tn - t8, 0.0) / (n - RT_MIN_ROWS) if n > RT_MIN_ROWS else (self.rt_row[g - 1] if g else 0.0)
                self.rt_row[g], self.rt_lat[g] = row, max(t8 - RT_MIN_ROWS * row, 0.25 * t8)
            self.rt_ev = []
        else:
            self._trace(self.gback, self.logs, 0, h)
        # (a tile's cost a sample, by height: a whole band of 8 rows' to begin with, then what tiles there take)
        self.rt_k = (self.rt_lat + RT_MIN_ROWS * self.rt_row) / (RT_MIN_ROWS * w)
        self._swap_trace(logs)
        self._lv_view()                                  # (live shadows: what goes by the camera)
        self._detail_begin(self.fade <= 0.0)             # (fade 0: a change of fireplace, inside the render loop)
        self._find_cracks(self.logs_h[self.logs_h[:, 7] > 0])    # (at once, the first time: nothing is on screen yet)
        self.crack_job = None
        launch_2d(self.k["lf_src"], GW, GH * NL, (self.geo, self.gsm, self.logs, self.fA, self.fB, self.fC, self.bed, self.P))
        self._mirror = m

        # slow state
        self.t = float(self.rng.uniform(0.0, 600.0))
        self.frame = 0
        self.long_frame_ms, self.long_frames = 15000.0, max(int(getattr(self, "long_frames", 0) or 0), 120)
        # (a fire's first two seconds are its making, not its running cost: the whole picture traced, the fit's first
        # measures, the transition in, up to 21 ms a render on the P4000, and the renderer showed it at 30 fps for the
        # 10 s until its try, 23 Dec.  Said dear, as after a change of fireplace: layers.py and the fit leave them out)
        self.jets: list[dict] = []
        self.next_jet = 0.5
        self.next_pop = 0.4
        self.spk_ptr = 0
        self.puff = 0.0
        pre = dict(params)
        pre["pulse"] = 0.0
        pre["speed"] = 1.0
        for _ in range(100):                             # 1.7 s: the first frame is already a burning fire
            self._advance(pre, 1.0 / 60.0, draw=False)

    def _lv_view(self) -> None:
        """Live shadows: what goes by the camera, set at setup and again when the camera moves (_review), after the
        picture has been traced.  The fire's box on the screen (the pile's width and a little over; from the bed to
        over the top place) in the cells of the mip lf_chain reads the flames' light from (b2), and the same box in
        the scene; and what of the picture's baked light is not the flames' own (the room's return of the fire's
        light, the hearth's): the pre-pass again, whole, with the places out of reach and no logs or lumps, so
        sample for sample what the picture has of it.  (The brick hearth has none.)"""
        cp, w, h = self.ctx.cp, self.w, self.h
        CAM, (tanh, asp, shift), src = self.fp["cam"], self.proj, self._view_pts[0]
        us = [((px - CAM[0]) / ((CAM[2] - pz) * tanh * asp) + 1.0) * 0.5 for px, py, pz in src]
        vof = lambda y_, z_: (1.0 - ((y_ - CAM[1]) / (CAM[2] - z_) - shift) / tanh) * 0.5  # noqa: E731
        zc_ = float(src[4][2])
        y0_, y1_ = -0.02, float(src[6][1]) + 0.12
        w2_, h2_ = self.mip_sz[4], self.mip_sz[5]
        hu_ = SHADOW_LIVE_BOX * 0.5 * (us[2] - us[0])
        i0 = min(max(int((us[1] - hu_) * w2_), 0), w2_ - 1)
        i1 = min(int(math.ceil((us[1] + hu_) * w2_)), w2_)
        j0 = min(max(int(vof(y1_, zc_) * h2_), 0), h2_ - 1)
        j1 = min(int(math.ceil(vof(y0_, zc_) * h2_)), h2_)
        gx_, gy_ = SHADOW_LIVE_GRID
        assert gx_ * gy_ <= 16
        # (lf_lv0's ball round the flames: see there.  The box gets this far towards its widest between two findings)
        fit_a = min((1.0 / 60.0) / max(SHADOW_LIVE_FIT_S, 1e-3), 1.0)
        self.lv_box = cp.asarray(np.array([zc_, SHADOW_LIVE_RMAX + 0.07, SHADOW_LIVE_DZ,
                                           (1.0 - (1.0 - fit_a) ** (SHADOW_LIVE_REDO + 6)) if SHADOW_LIVE_FIT > 0 else 1.0], np.float32))
        self.phi[24] = cp.asarray(np.array([i0, j0, max(i1 - i0, 1), max(j1 - j0, 1)], np.float32))
        self.phi[28] = self.phi[24]                      # (the widest the windows' box may be; lf_chain fits [24] to the flames)
        self.phi[29] = cp.asarray(np.array([fit_a, SHADOW_LIVE_FIT,
                                            SHADOW_LIVE_FIT_MIN, SHADOW_LEVEL.get(self.fp["name"], 1.0)], np.float32))
        self.phi[25] = cp.asarray(np.array([gx_, gy_, SHADOW_LIVE_EASE, 1.0 if SHADOW_LIVE > 0 else 0.0], np.float32))
        self.phi[26] = cp.asarray(np.array([zc_, SHADOW_LIVE_R, SHADOW_LIVE_RMIN, SHADOW_LIVE_RMAX], np.float32))
        self.phi[27] = cp.asarray(np.array([SHADOW_UNDER, SHADOW_LIVE_GAIN, SHADOW_LIVE_MIN, 0.0], np.float32))
        self.phi[116:].reshape(-1).view(cp.float16).reshape(-1, 4)[:, 0:3:2] = 1.0    # (V = M = 1 till lf_lv1 has run)
        self.lv_dirty, self.lv_at = True, -99
        self.gi_n = 0                                    # (the bounce light is gathered afresh: _gi_step)

    def _gi_step(self) -> None:
        """The bounce light: GI_FIRST rays a cell at once (a change of view, a fire's laying: a long frame, said), then
        GI_ROWS rows of cells a frame, GI_MORE rays each, till there are GI_RAYS."""
        k, ws, hs = self.k, self.lv_ws, self.lv_hs
        if self.gi_n >= GI_RAYS:
            return
        first = self.gi_n == 0
        n, y0, rows = (GI_FIRST, 0, hs) if first else (GI_MORE, self.gi_row, min(GI_ROWS, hs - self.gi_row))
        launch_2d(k["lf_gi0"], ws, rows, (self.lv_s0, self.lv_li, self.camp, self.lights, self.gi_ac, np.int32(ws), np.int32(hs),
                                          np.int32(n), np.int32(self.gi_n), np.int32(first), np.int32(y0)))
        self.gi_row = 0 if first else y0 + rows
        if first or self.gi_row >= hs:
            self.gi_n += n
            self.gi_row = 0
            launch_2d(k["lf_gi1"], ws, hs, (self.gi_ac, self.lv_s0, self.lv_li, self.gi_T, np.int32(ws), np.int32(hs)))

    def _review(self, zoom: float, vshift: float) -> None:
        """The camera looks closer or further, higher or lower (the zoom and vertical shift settings), and nothing
        else changes: the logs, the fuel, the gas and the flames are where they were in the room.  What goes by
        the camera is set again as setup sets it (the same sums: keep the two alike) and the picture of the place
        and the logs is traced again, whole, in this frame; the sharpening layer follows as after a change of
        fireplace.  (It was the whole fire laid again, through black: owner, 23 Dec: "isn't it just a display
        transformation?")"""
        ctx, cp, h = self.ctx, self.ctx.cp, self.h
        base = fireplace(self.fp["name"])
        self.zoom, self.vshift = min(max(zoom, 0.6), 2.0), min(max(vshift, -0.4), 0.4)
        vh = base["view_h"] / self.zoom
        self.fp = dict(self.fp, view_h=vh, floor_at=base["floor_at"] / self.zoom + self.vshift * vh)
        CAM, VIEW_H, FLOOR_AT = self.fp["cam"], self.fp["view_h"], self.fp["floor_at"]
        DOM_W, DOM_H, X0, CELL, ZL = self.box
        asp = ctx.width / ctx.height
        tanh = max(0.5 * VIEW_H / CAM[2], 0.6 / CAM[2] / asp / self.zoom)
        shift = (-FLOOR_AT + tanh * CAM[2] - CAM[1]) / CAM[2]
        self.proj = (tanh, asp, shift)
        self.cam = (asp, tanh, shift)
        Ph = self.Ph
        for l in range(NL):
            t = CAM[2] - ZL[l]
            Ph[P_IDX["AX0"] + l] = t * 2.0 * tanh * asp / DOM_W * EW
            Ph[P_IDX["BX0"] + l] = (CAM[0] - t * tanh * asp - X0) / DOM_W * EW
            Ph[P_IDX["AY0"] + l] = 2.0 * t * tanh / DOM_H * EH
            Ph[P_IDX["BY0"] + l] = EH * (1.0 - (CAM[1] + t * (tanh + shift)) / DOM_H)
        src, places = self._view_pts
        phi = cp.asnumpy(self.phi)                       # (the places' shares so far, [.., 2:4], are kept)
        for c, (px, py, pz) in enumerate(src):
            t = CAM[2] - pz
            phi[16 + c, 0] = ((px - CAM[0]) / (t * tanh * asp) + 1.0) * 0.5
            phi[16 + c, 1] = (1.0 - ((py - CAM[1]) / t - shift) / tanh) * 0.5
        phi[23, 0] = (SHADOW_SHARE * 0.25 * (src[2][0] - src[0][0]) / (CAM[2] * tanh)) ** 2
        self.phi.set(phi)
        for c, (px, py, pz) in enumerate(places):
            t = CAM[2] - pz
            Ph[P_IDX["CU0"] + 2 * c] = ((px - CAM[0]) / (t * tanh * asp) + 1.0) * 0.5
            Ph[P_IDX["CV0"] + 2 * c] = (1.0 - ((py - CAM[1]) / t - shift) / tanh) * 0.5
        self.pxm = 2.0 * tanh * CAM[2] / h
        for camp in (self.camp, self.camp_keep):
            camp[3], camp[4], camp[5] = np.float32(tanh), np.float32(asp), np.float32(shift)
            camp[FP_AT + FP_PXM] = np.float32(self.pxm)
        # the picture again: the pile as it is now, whole, at once (a re-trace under way was of the old view)
        new = self.tgt.copy()
        self.cur = new
        self._lay_coals(new)
        G = new.astype(np.float32)
        self.rt, self.rt_ns, self.rt_rough = None, 4, False
        self.long_frame_ms, self.long_frames = 15000.0, 90      # (a long frame, said: guard.py, layers.py)
        self._trace(self.gback, cp.asarray(G.reshape(-1)), 0, h)
        self._swap_trace(G)
        self._lv_view()                                  # (live shadows: what goes by the camera, as setup)
        self.rt_fuel_t, self.shape_dirty, self.shape_mark = self.fuel_t, False, True
        self.live_until, self.live_job = {}, None
        self._detail_begin(True)
        self._review_at = self.frame
        log.info("log_fire: zoom %.2f, vertical shift %+.2f: the picture traced again", self.zoom, self.vshift)

    more = None                                          # how much more light an HDR screen gets (lf_comp, own_hdr.py)

    def _more(self, w: int, h: int):
        if not self.hdr_on:
            return np.uint64(0)
        if self.more is None or self.more.shape[:2] != (h, w):
            self.more = self.ctx.cp.zeros((h, w, 4), self.ctx.cp.uint8)
        return self.more

    def close(self) -> None:
        self.hdr_close()
        self.more = None
        if getattr(self, "pile", None) is not None:
            self.pile.close()                            # (its process ends with it)
            self.pile = None
        self.va = self.vb = self.pa = self.pb = self.dv = self.s = self.q = self.geo = self.E = self.E0 = self.m = self.mu = None
        self.g0 = self.g1 = self.g2 = self.buf = self.mip = None
        self.det = self.det_q = self.det_job = None
        self.lv_s0 = self.lv_mk = self.lv_li = self.lv_ld = self.lv_gi = self.lv_box = None
        self.g3 = self.g4 = self.g5 = self.g6 = self.gback = self.gsm = self.fA = self.fA1 = self.fB = self.fC = self.bed = self.bed1 = None

    # ------------------------------------------------------------------ helpers
    def _crack_slice(self, logs: np.ndarray, l: int, step: int, r0: int = 0, r1: int | None = None) -> list:
        """One slice's crack places (see _find_cracks), looked for every `step` cells (rows r0 .. r1 of them)."""
        DOM_W, DOM_H, X0, CELL, ZL = self.box             # (the fireplace's own gas box: fire_box)
        xs = X0 + (np.arange(0, GW, step) + 0.5) / GW * DOM_W
        ys = ((1.0 - (np.arange(0, GH, step) + 0.5) / GH) * DOM_H)[r0:r1]
        gx, gy = np.meshgrid(xs, ys)
        pts = []
        p = np.stack([gx, gy, np.full_like(gx, ZL[l])], -1)
        d = _pile_sdf(logs, p)
        e = 0.004
        near = (d > 0.0) & (d < 0.009) & (np.abs(gx) < 0.3) & (gy > 0.02)
        iys, ixs = np.nonzero(near)
        q = p[iys, ixs]
        if len(q):
            d4 = _pile_sdf(logs, q + np.array([(e, 0, 0), (-e, 0, 0), (0, e, 0), (0, -e, 0)])[:, None, :])   # (one pass, not four)
            nx, ny = (d4[0] - d4[1]) / (2 * e), (d4[2] - d4[3]) / (2 * e)
            for k in np.nonzero(ny > -0.2)[0]:
                pts.append((l, ixs[k] * step + 0.5 * step, (iys[k] + r0) * step + 0.5 * step, float(nx[k]), float(-ny[k])))
        return pts

    def _find_cracks(self, logs: np.ndarray) -> None:
        """Places a crack jet or a pop of sparks can come from: points just above a log in each slice, with
        the way out of the wood (scalar-cell coords)."""
        pts = []
        for l in range(NL):
            pts += self._crack_slice(logs, l, 4)
        self.cracks = pts or [(1, -self.box[2] / self.box[0] * GW, GH * 0.8, 0.0, -1.0)]     # (under the fire's middle)

    # ------------------------------------------------------------------ the fuel: geometry and the slow decisions
    def _lay_coals(self, logs: np.ndarray) -> None:
        """The bed's lumps for the next trace, from the bed as the fuel's tick last read it (half a second old
        at most: no read-back here, which waited for the GPU)."""
        c = fp_coals(lay_coals(self.sites, self.bed_h, np.asarray(logs, np.float64)), self.fp)
        buf = np.zeros(MAXCO * 8, np.float32)
        buf[:c.size] = c.reshape(-1)
        self.coals.set(buf)
        self.ncoal = len(c)

    def _trace(self, bufs: list, logs_gpu, y0: int, rows: int, ns: int = 4, x0: int = 0, cols: int = 0,
               keep: int = 0) -> None:
        """Trace rows y0 .. y0 + rows of the picture's pre-pass into bufs, for the pile logs_gpu (all of each row,
        or `cols` columns of it from x0).  `keep`: only these logs are drawn again (bit j = log j), the rest of
        what is there is left as it is."""
        if bufs[1] is self.g1:
            self.lv_dirty = True                         # (the picture itself is traced into: live shadows' cells)
        camp = self.camp
        if keep:
            if keep != self.keep_set:
                self.camp_keep[7] = float(keep)
                self.keep_set = keep
            camp = self.camp_keep
        MAX_LOGS = self.nslot                            # (the fireplace's own places for logs)
        w, h = self.w, self.h
        four = ns == 4 and GBUF_THREADS and (GBUF_ALL or not self.fp["kind"])
        launch_2d(self.k["lf_gbuf_r" if four else "lf_gbuf"], 2 * 32 * (-(-(cols or w) // 32)) if four else (cols or w),
                  2 * 8 * (-(-rows // 8)) if four else rows,
                  (bufs[0], bufs[1], bufs[2], np.int32(w), np.int32(h), logs_gpu,
                                                      np.int32(MAX_LOGS), camp, self.lights, bufs[3], bufs[4],
                                                      self.fA, np.int32(y0), self.coals, np.int32(self.ncoal),
                                                      np.int32(ns), np.int32(x0), self.ls, bufs[5], bufs[6]))

    def _log_boxes(self, a: np.ndarray, b: np.ndarray) -> list:
        """Where a log is in the picture (`a`: as it is shown) and where it is now (`b`), closely: boxes x0, y0, x1,
        y1 in pixels, clipped to the picture: several along its length (a log lying aslant fills little of the
        upright box round all of it), one for both places where it has hardly moved.  Either may be no log (no
        radius).  The log only: its shadow on the floor waits for the whole trace that follows when it stops."""
        tanh, asp, shift = self.proj
        cam, w, h, pad = self.fp["cam"], self.w, self.h, 8
        G = np.stack([g for g in (a, b) if g[7] > 0]).astype(np.float64)
        r = G[:, 7] + self._shape_pad() + 0.004          # (its drawn surface, not only the pile's capsule)
        e = np.stack([G[:, 0:3], G[:, 0:3] + G[:, 6:7] * G[:, 3:6]], 1)      # its two ends [m, 2, 3]
        kx, ky, cy = 0.5 * w / (tanh * asp), 0.5 * h / tanh, 0.5 * h * (1.0 + shift / tanh)

        def px(p):
            t = np.maximum(cam[2] - p[..., 2], 0.05)
            return 0.5 * w + kx * (p[..., 0] - cam[0]) / t, cy - ky * (p[..., 1] - cam[1]) / t

        ex, ey = px(e)
        thick = 2.0 * float(r.max()) * ky / max(cam[2] - float(e[..., 2].max()), 0.05) + 2 * pad
        # (n boxes of a log dx by dy on screen and `thick` across: dx dy / n + thick (dx + dy) + n thick^2 pixels)
        aslant = float(np.sqrt(np.abs(ex[:, 1] - ex[:, 0]) * np.abs(ey[:, 1] - ey[:, 0])).max())
        n = int(min(max(round(aslant / thick), 1), 8))
        cor = np.array([(sx, sy, sz) for sx in (-1.0, 1.0) for sy in (-1.0, 1.0) for sz in (-1.0, 1.0)])
        c = e[:, 0:1, :] + np.linspace(0.0, 1.0, n + 1)[None, :, None] * (e[:, 1:2, :] - e[:, 0:1, :])
        x, y = px(c[:, :, None, :] + r[:, None, None, None] * cor)            # [m, n + 1, 8]
        xa, xb, ya, yb = x.min(2), x.max(2), y.min(2), y.max(2)
        R = np.stack([np.clip(np.minimum(xa[:, :-1], xa[:, 1:]) - pad, 0, w), np.clip(np.minimum(ya[:, :-1], ya[:, 1:]) - pad, 0, h),
                      np.clip(np.maximum(xb[:, :-1], xb[:, 1:]) + pad + 1, 0, w),
                      np.clip(np.maximum(yb[:, :-1], yb[:, 1:]) + pad + 1, 0, h)], -1).astype(np.int64).tolist()

        def ar(q):
            return max(q[2] - q[0], 0) * max(q[3] - q[1], 0)

        out = R[0]
        if len(R) == 2:
            out = []
            for qa, qb in zip(R[0], R[1]):
                u = [min(qa[0], qb[0]), min(qa[1], qb[1]), max(qa[2], qb[2]), max(qa[3], qb[3])]
                out += [u] if ar(u) <= ar(qa) + ar(qb) else [qa, qb]
        return [tuple(q) for q in out if ar(q) > 0]

    def _log_rect(self, g: np.ndarray) -> tuple:
        """The part of the picture a log takes up, with the floor under it: x0, y0, x1, y1 in pixels (unclipped)."""
        tanh, asp, shift = self.proj
        e = np.stack([g[0:3], g[0:3] + g[6] * g[3:6]])
        r = float(g[7]) + self._shape_pad() + 0.006      # (its drawn surface, not only the pile's capsule)
        pts = (e[:, None, :] + r * np.array([(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])[None]).reshape(-1, 3)
        fl = pts.copy()
        fl[:, 1] = 0.0                                   # (its shadow and its glow on the floor go with it)
        pts = np.concatenate([pts, fl])
        cam = self.fp["cam"]                             # (the fireplace's own: not the brick hearth's for all)
        t = np.maximum(cam[2] - pts[:, 2], 0.05)
        x = ((pts[:, 0] - cam[0]) / (t * tanh * asp) + 1.0) * 0.5 * self.w
        y = (1.0 - ((pts[:, 1] - cam[1]) / t - shift) / tanh) * 0.5 * self.h
        return float(x.min()), float(y.min()), float(x.max()), float(y.max())

    def _live_trace(self, force: bool = False) -> bool:
        """Something in the pile is moving: the part of the picture it moves in is drawn again this frame, in
        place, so it moves as the bodies do (60 times a second, not a strip-trace's seven).  Quick samples while it
        moves, and only the moving logs are drawn (_trace's `keep`): the whole picture is traced again at full
        quality behind and swapped in, while they creep and once more when they stop.  True when it drew.
        `force`: every log that is not where it is shown is drawn now, whatever it costs (a whole trace has just
        been swapped in, of the pile as it was when it began)."""
        MAX_LOGS = self.nslot                            # (the fireplace's own places for logs)
        tgt, shown = self.tgt, self.logs_h
        box, movers = None, []
        for j in range(MAX_LOGS):
            a, b = shown[j].astype(np.float64), tgt[j]
            if a[7] <= 0 and b[7] <= 0:
                continue
            far = 1.0                                    # (a log come or gone: first)
            if a[7] > 0 and b[7] > 0:
                far = max(float(np.abs(a[0:3] - b[0:3]).max()),
                          float(np.abs(a[0:3] + a[6] * a[3:6] - b[0:3] - b[6] * b[3:6]).max()))
                if far < 2.5e-4 and (j not in self.crumble or abs(a[7] - b[7]) < 2.5e-4):
                    continue                             # (a pixel at 4K; burning thinner is the slow re-trace's)
                if self.rt_timed and not force and far < LIVE_CREEP and j not in self.crumble \
                        and self.frame >= self.live_until.get(j, 0):
                    continue                             # (crept: the whole trace's; see LIVE_CREEP)
                self.live_until[j] = self.frame + 30
                far = max(far, abs(float(a[7] - b[7])))
            movers.append((far, j))
            for g in (a, b):
                if g[7] > 0:
                    r = self._log_rect(g)
                    box = r if box is None else (min(box[0], r[0]), min(box[1], r[1]), max(box[2], r[2]), max(box[3], r[3]))
        if box is None:
            return False
        pad = 12
        x0, y0 = max(int(box[0]) - pad, 0), max(int(box[1]) - pad, 0)
        x1, y1 = min(int(box[2]) + pad + 1, self.w), min(int(box[3]) + pad + 1, self.h)
        area = max(x1 - x0, 0) * max(y1 - y0, 0)
        keep = 0
        for _, j in movers:
            keep |= 1 << j
        # (carried or falling: this frame is its; the whole trace waits.  Creeping: the trace goes on)
        self.live_fast = max(f for f, _ in movers) >= LIVE_FAST
        if self.rt_timed and not force and not self.live_fast and all(self.tgt[j, 7] > 0 and shown[j, 7] > 0 for _, j in movers) \
                and (area > self._live_cap() or self.live_job is not None):
            return self._live_slow(movers)
        self.live_job = None                             # (a log carried or falling, come or gone, or a swap: at once)
        if area > LIVE_SAMPLES:
            return self._live_each(movers, keep, force)
        lim = self._live_cap() if self.rt_timed and not force else LIVE_SAMPLES
        if self.rt_timed and LIVE_LONE and not force and area > lim and self.frame - self.live_at < 2:
            return True                                  # (over LIVE_MS: every other frame; see LIVE_LONE)
        self.live_at = self.frame
        new = tgt.astype(np.float32)
        self.logs_h = new.copy()
        self.cur = tgt.copy()
        self.logs.set(new.reshape(-1))
        # (a whole trace under way goes on: what moves meanwhile is drawn again when it is swapped in)
        self.rt_rough = True                             # ... and one more is owed when this stops
        for j in range(MAX_LOGS):
            if self.pending[j] and new[j, 7] > 0:
                self.pending[j] = False
        if x1 > x0 and y1 > y0:
            ns = 4 if 4 * area <= lim else (2 if 2 * area <= lim else 1)
            self._trace([self.g0, self.g1, self.g2, self.g3, self.g4, self.g5, self.g6], self.logs, y0, y1 - y0, ns, x0, x1 - x0, keep)
        return True

    def _live_each(self, movers: list, keep: int = 0, force: bool = False) -> bool:
        """The box of everything moving is over LIVE_SAMPLES (the pile shifting as a log lands, a log carried in
        across the picture): drawn whole each frame it cost 12 to 32 ms on a frame of 4 to 8, and the renderer
        held the whole fire to every fourth frame for as long as anything moved (21 Dec).  So each moving log is
        drawn by itself, in close boxes along its length (_log_boxes), in place and in this frame.  One that is
        carried or falling (LIVE_FAST from where it is shown) is drawn every frame, whatever it costs: it is
        always where it is.  The slow ones (a pile settling) take turns, the one furthest behind first, one a
        frame at least and more while the cap allows; one left out stays as it is shown, whole, and is further
        behind next frame, so its turn comes.  Every box is drawn for the pile as it is shown (the logs drawn
        now where they are, the rest where they were), so a box's edge never cuts a log in two."""
        tgt, new, cur = self.tgt, self.logs_h.copy(), self.cur.copy()
        used, slow, boxes = 0, 0, []
        pend = list(self.pending)
        for far, j in sorted(movers, reverse=True):
            bx = self._log_boxes(self.logs_h[j], tgt[j])
            cost = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in bx)
            if far < LIVE_FAST:
                if slow and used + cost > LIVE_SAMPLES and not force:
                    break                                # (in turn: the furthest behind is never passed over)
                slow += 1
            used += cost
            boxes += bx
            new[j], cur[j] = tgt[j], tgt[j]
            if self.pending[j] and new[j, 7] > 0:
                self.pending[j] = False
        if self.rt_timed and LIVE_LONE and not force and used > self._live_cap() and self.frame - self.live_at < 2:
            for j, v in enumerate(pend):                 # (not this frame: as it is shown, and next frame's)
                self.pending[j] = v
            return True
        self.live_at = self.frame
        self.logs_h, self.cur = new, cur
        self.logs.set(new.reshape(-1))
        # (a whole trace under way goes on: what moves meanwhile is drawn again when it is swapped in)
        self.rt_rough = True                             # ... and one more is owed when this stops
        front = [self.g0, self.g1, self.g2, self.g3, self.g4, self.g5, self.g6]
        for x0, y0, x1, y1 in boxes:
            self._trace(front, self.logs, y0, y1 - y0, 1, x0, x1 - x0, keep)
        return True

    # ------------------------------------------------------------------ the detail layer
    def _detail_begin(self, relaid: bool) -> None:
        """What is built round the fire, at the output's own pixels.  The picture is drawn at render_scale x the
        output and scaled up; the flames are soft anyway, but brick, stone, tile and iron stand still and need not
        be.  So, once when a fire is laid: what is built and the hearth floor (no logs, no lumps of the bed) are
        traced at the picture's size and again at the output's, and what is kept is the gain, a byte an output
        pixel, that takes the first scaled up to the second (lf_gbuf_q).  The last step multiplies by it as far as
        each pixel's light is the surround's own (lf_comp's alpha; phi[7].x says there is a layer).
        `relaid`: a change of fireplace, inside the render loop: if it is taken to cost more than DETAIL_BLOCK_MS
        it is made in slices over frames (_detail_step) and fades in.  The same size as the output: no layer."""
        cp, W, H, w, h = self.ctx.cp, self.ctx.width, self.ctx.height, self.w, self.h
        self.det = self.det_q = self.det_job = None
        self.det_k = 0.0
        if not DETAIL or (W, H) == (w, h):
            return
        if getattr(self, "det_lut", None) is None:
            self.det_lut = cp.asarray((2.0 ** ((np.arange(256) - 128.0) / 96.0) - 1.0).astype(np.float32))
        camp = self.camp.copy()
        camp[FP_AT + FP_PXM] = self.pxm * h / H          # (the output's pixels: the materials' fine scale comes in)
        self.det_q = cp.empty((h, w), cp.float32)
        # (the room's own light beside the fire's, as lf_comp has them: P_AMB / P_LIGHT over a place's level; the
        # flames' light is shared among the places, so with seven each has about 0.3 of it, with three 0.7)
        job = {"stage": 0, "row": 0, "col": 0, "det": cp.empty((H, W), cp.uint8), "camp": camp, "k": 1.0, "at": -9, "ev": [],
               "ca": 0.0015 * self.fp["light"] / (1.1 * 2.1 / globals().get("LIGHT_NCH", 3))}
        # what it will cost (ms), by the first trace's own times (a sample a pixel of the picture, by height)
        # (measured beside a whole pre-pass on both cards: 0.8 to 2.4 of one for four samples there and two a pixel at
        # twice the size, the bonfire the most, where the samples-for-samples count would say 3: so 0.8 of the count)
        est = 0.8 * float(np.repeat(self.rt_row, RT_SEG)[:h].sum()) * (4.0 + DETAIL_NS * W * H / (w * h))
        if relaid and self.rt_timed and est > DETAIL_BLOCK_MS:
            self.det_job = job
            return
        self._detail_band(job, 0, 0, h)
        self._detail_band(job, 1, 0, H)
        self._detail_done(job, 1.0)

    def _detail_band(self, job: dict, stage: int, y0: int, rows: int, x0: int = 0, cols: int = 0) -> None:
        """Rows y0 .. y0 + rows of the detail layer's trace (all of each, or `cols` columns from x0): stage 0 the
        picture's size, stage 1 the output's."""
        i32, f32 = np.int32, np.float32
        W, H = (self.w, self.h) if stage == 0 else (self.ctx.width, self.ctx.height)
        ns = 4 if stage == 0 else DETAIL_NS
        # (a thread a sample: twice the columns for two or more, twice the rows for more than two; 16 x 8 or 16 x 4
        # pixels to a block)
        launch_2d(self.k["lf_gbuf_q"], (2 if ns > 1 else 1) * 32 * (-(-(cols or W) // 32)), (2 if ns > 2 else 1) * 8 * (-(-rows // 8)),
                  (self.det_q, job["det"], i32(W), i32(H), i32(self.w), i32(self.h), self.logs,
                   self.camp if stage == 0 else job["camp"], self.lights, self.fA, self.coals, self.ls, i32(y0),
                   i32(ns), i32(stage), f32(2e-5), f32(job["ca"]), i32(x0)))

    def _detail_done(self, job: dict, k: float) -> None:
        self.det, self.det_q, self.det_job, self.det_k = job["det"], None, None, k
        self.phi[7, 0] = 1.0                             # (lf_comp: the surround's share of each pixel, in the alpha)

    def _detail_step(self, dt: float) -> None:
        """A frame's part of a detail layer being made in slices (a change of fireplace), from the room the frame
        has as a re-trace's band is (and not while one is under way); then its fading in."""
        job = self.det_job
        if job is None:
            if self.det is not None and self.det_k < 1.0:
                self.det_k = min(self.det_k + max(dt, 0.0) / DETAIL_FADE_S, 1.0)
            return
        cu = self.ctx.cp.cuda
        while job["ev"] and job["ev"][0][1].done:        # (its own bands' times: what it takes a row to cost)
            e0, e1, want = job["ev"].pop(0)
            job["k"] *= 1.0 + 0.3 * (min(max(cu.get_elapsed_time(e0, e1) / want, 0.25), 4.0) - 1.0)
        if self.rt is not None or self.own_ms is None:
            return
        per = float(getattr(self, "allow_ms", 0.0) or 0.0) or 700.0 * (self.dt_frame or 1.0 / 60.0)
        room = min(0.8 * per - RT_MARGIN - self.own_ms, DETAIL_MS)
        if room < 0.3:                                   # (no room under what holds a scene back: a lone band, every
            if self.frame - job["at"] < 2:               # other frame at the most, as _band_rows has it)
                return
            room = min(max(per - RT_MARGIN_FAST - self.own_ms, 0.3), DETAIL_MS)
        stage, y0, x0 = job["stage"], job["row"], job["col"]
        W, H = (self.w, self.h) if stage == 0 else (self.ctx.width, self.ctx.height)
        g = min(y0 * self.h // H, self.h - 1) // RT_SEG
        # (what a row here is taken to cost: the picture's pre-pass's, a sample a pixel, by its samples and its
        # width; job["k"]: what its own bands have taken beside that)
        c = (4 if stage == 0 else DETAIL_NS) * W / self.w * job["k"]
        row, lat = c * max(float(self.rt_row[g]), 1e-5), c * float(self.rt_lat[g])
        c8 = lat + 8 * row
        if x0 or c8 > room:                              # (8 whole rows are more than the room: by tiles, as _band_tile)
            rows, cols = min(8, H - y0), min(max(int(room / c8 * W) // 32 * 32, 320), W - x0)
            want = c8 * cols / W
        else:
            rows, cols, want = min(max(int((room - lat) / row) // 8 * 8, 8), H - y0), 0, 0.0
            want = lat + rows * row
        e0, e1 = cu.Event(), cu.Event()
        e0.record()
        self._detail_band(job, stage, y0, rows, x0, cols)
        e1.record()
        job["ev"].append((e0, e1, want))
        if self.fr_now is not None:
            self.fr_now[2].append((e0, e1))              # (not the render's own cost: _frame_times)
        job["at"] = self.frame
        if cols and x0 + cols < W:
            job["col"] = x0 + cols
        else:
            job["row"], job["col"] = y0 + rows, 0
        if job["row"] >= H:
            if stage == 0:
                job["stage"], job["row"] = 1, 0
            else:
                self._detail_done(job, 0.0)

    def _time_trace(self, bufs: list, logs_gpu, y0: int, rows: int, ns: int, x0: int = 0, cols: int = 0) -> None:
        """A band of a whole trace, timed (CUDA events: nothing waits for them)."""
        cu = self.ctx.cp.cuda
        e0, e1 = cu.Event(), cu.Event()
        e0.record()                                      # (on the stream the trace itself goes on: the current one)
        self._trace(bufs, logs_gpu, y0, rows, ns, x0, cols)
        e1.record()
        self.rt_ev.append((e0, e1, y0, rows, ns, cols))
        if self.fr_now is not None:
            self.fr_now[2].append((e0, e1))

    def _band_ms(self, y0: int, rows: int) -> float:
        """What a band of `rows` rows from y0 is taken to cost, a sample a pixel (ms)."""
        return float(self.rt_lat[y0 // RT_SEG] + self.rt_row[np.arange(y0, y0 + rows) // RT_SEG].sum())

    def _band_fit(self, y0: int, room: float) -> int:
        """The rows from y0 that fit in `room` ms at this re-trace's samples a pixel."""
        room = room / self.rt_ns - float(self.rt_lat[y0 // RT_SEG])
        if room <= 0.0:
            return 0
        return int(np.searchsorted(np.cumsum(self.rt_row[np.arange(y0, self.h) // RT_SEG]), room, side="right"))

    def _band_times(self) -> None:
        """The bands whose times are in: the two costs where each was, eased towards what it took (one that
        was held up by something else on the card counts for no more than four times what was expected)."""
        cu = self.ctx.cp.cuda
        while self.rt_ev and self.rt_ev[0][1].done:
            e0, e1, y0, rows, ns, cols = self.rt_ev.pop(0)
            if cols:                                     # (a tile: its cost a sample, where it was)
                g = y0 // RT_SEG
                want = ns * 8 * (32 * -(-cols // 32)) * float(self.rt_k[g])
                if want > 0.0:
                    self.rt_k[g] *= 1.0 + 0.3 * (min(max(cu.get_elapsed_time(e0, e1) / want, 0.25), 4.0) - 1.0)
                continue
            want = ns * self._band_ms(y0, rows)
            if want > 0.0:
                k = 1.0 + 0.3 * (min(max(cu.get_elapsed_time(e0, e1) / want, 0.25), 4.0) - 1.0)
                a, b = y0 // RT_SEG, -(-(y0 + rows) // RT_SEG)
                self.rt_lat[a:b] *= k
                self.rt_row[a:b] *= k
                self.rt_k[a:b] = np.maximum(self.rt_k[a:b] * k, (self.rt_lat[a:b] + RT_MIN_ROWS * self.rt_row[a:b]) / (RT_MIN_ROWS * self.w))
        del self.rt_ev[:-64]

    def _band_rows(self, y0: int) -> int:
        """Rows of the whole re-trace for this frame, from row y0: what fits the room the frame has.  The renderer
        allows a render 0.7 of a frame and brings a held scene back under 0.8 of that: a frame with a band is to
        stay under the second, less a margin (under the first while something is falling: the trace is its
        motion).  Where not even the least band fits under that (its fixed part is more than the room: a dear
        fireplace on a slow card), a band goes in every other frame at the most, up to the renderer's own limit:
        it counts a render's cost as the lesser of two in a row, so a lone one does not hold the scene back.
        Nought: no band this frame."""
        h = self.h
        if self.own_ms is None:                          # (no render timed yet: as the count had it)
            return min(-(-h // self.rt_frames), h - y0)
        per = float(getattr(self, "allow_ms", 0.0) or 0.0) or 700.0 * (self.dt_frame or 1.0 / 60.0)
        hard = per - RT_MARGIN_FAST - self.own_ms
        soft = hard if self.rt_ns == 1 else 0.8 * per - RT_MARGIN - self.own_ms
        least = min(RT_MIN_ROWS, h - y0)
        rows = self._band_fit(y0, min(soft, RT_MAX_MS))
        if rows < least:
            return -1                                    # (not even the least band: by tiles, _band_tile)
        return min(rows, h - y0)

    def _band_tile(self, y0: int, col: int) -> int:
        """Columns of the 8 rows from y0, from column `col`, for this frame: where 8 whole rows cost more than the
        room (a dear fireplace on a slow card: 3.6 ms in the bonfire on the P4000), as many columns of them as
        fit it, RT_TILE_MS at the most; the rest of the rows in the frames after, so the whole trace takes more
        frames and no frame much more time.  Where not even RT_MIN_COLS fit (the render alone is at the level),
        a tile of RT_TILE_MS every other frame at most: a lone dear render the renderer does not count.
        Nought: none this frame."""
        per = float(getattr(self, "allow_ms", 0.0) or 0.0) or 700.0 * (self.dt_frame or 1.0 / 60.0)
        hard = per - RT_MARGIN_FAST - self.own_ms
        soft = hard if self.rt_ns == 1 else 0.8 * per - RT_MARGIN - self.own_ms
        c = 8 * self.rt_ns * max(float(self.rt_k[y0 // RT_SEG]), 1e-9)          # (ms a column)
        cols = int(min(soft, RT_TILE_MS) / c) // 32 * 32
        if cols < RT_MIN_COLS:
            if self.frame - self.rt_band_at < 2:
                return 0
            cols = max(int(min(hard, RT_TILE_MS) / c) // 32 * 32, RT_MIN_COLS)
        return min(cols, self.w - col)

    def _catch_up(self, rt: dict) -> bool:
        """A whole trace is done, of the pile as it was when it began; some logs have crept since.  They used to
        be drawn all at once in the frame of the swap, whatever that cost (440k samples, 8 ms on the P4000: the
        19 ms frame every minute or so).  They are drawn into the trace behind the picture first, in their close
        boxes, so many samples in a frame and not in two frames running, and then it is swapped.  True while
        there is more to draw.  (A log come, gone, carried or falling is the swap's own, as before.)"""
        if not RT_CATCH:
            return False
        job = rt.get("catch")
        if job is None:
            if rt.get("caught", 0) >= 3:
                return False
            G, tgt, boxes, keep, moved = rt["G"], self.tgt, [], 0, []
            for j in range(self.nslot):
                a, b = G[j].astype(np.float64), tgt[j]
                if a[7] <= 0 and b[7] <= 0:
                    continue
                if a[7] <= 0 or b[7] <= 0:
                    return False
                far = max(float(np.abs(a[0:3] - b[0:3]).max()),
                          float(np.abs(a[0:3] + a[6] * a[3:6] - b[0:3] - b[6] * b[3:6]).max()))
                if far < 2.5e-4 and (j not in self.crumble or abs(a[7] - b[7]) < 2.5e-4):
                    continue
                if far >= LIVE_FAST:
                    return False
                boxes += self._log_boxes(G[j], tgt[j])
                keep |= 1 << j
                moved.append(j)
            if not boxes:
                return False
            for j in moved:
                G[j] = tgt[j]
            rt["Gg"].set(G.astype(np.float32).reshape(-1))
            job = rt["catch"] = {"boxes": boxes, "keep": keep}
            rt["caught"] = rt.get("caught", 0) + 1
        if self.frame - self.rt_band_at < 2:
            return True
        cu, used = self.ctx.cp.cuda, 0
        e0, e1 = cu.Event(), cu.Event()
        e0.record()
        while job["boxes"]:
            x0, y0, x1, y1 = job["boxes"][0]
            area = max(x1 - x0, 0) * max(y1 - y0, 0)
            cap = min(RT_CATCH_SAMPLES, self._live_cap())
            ns = 4 if 4 * area <= cap else (2 if 2 * area <= cap else 1)
            if used and used + ns * area > cap:
                break
            job["boxes"].pop(0)
            used += ns * area
            if area > 0:
                self._trace(self.gback, rt["Gg"], y0, y1 - y0, ns, x0, x1 - x0, job["keep"])
        e1.record()
        if self.fr_now is not None:
            self.fr_now[2].append((e0, e1))
        self.rt_band_at = self.frame
        if not job["boxes"]:
            rt["catch"] = None
        return True

    def _live_cap(self) -> float:
        """Pre-pass samples a frame for what creeps: LIVE_MS of them at what a sample costs here, LIVE_SAMPLES at most."""
        c = float(np.median(self.rt_row)) / self.w if self.rt_timed else 0.0
        return min(LIVE_SAMPLES, LIVE_MS / c) if c > 0.0 else LIVE_SAMPLES

    def _live_slow(self, movers: list) -> bool:
        """Logs that creep (none carried or falling): one at a time, the one furthest behind first, its close boxes
        over as many frames as _live_cap allows (one box a frame at least), drawn for where it was when its turn
        began; it is shown there once the last box is in.  (Whole in one frame, a log's boxes were 200-300k samples:
        11-13 ms on the P4000.)"""
        job = self.live_job
        if job is None or all(j != job["j"] for _, j in movers):
            far, j = max(movers)
            job = self.live_job = {"j": j, "pose": self.tgt[j].copy(), "boxes": self._log_boxes(self.logs_h[j], self.tgt[j])}
            g = self.logs_h.copy()
            g[j] = job["pose"]
            self.logs.set(g.astype(np.float32).reshape(-1))
        j, cap, used = job["j"], self._live_cap(), 0
        front = [self.g0, self.g1, self.g2, self.g3, self.g4, self.g5, self.g6]
        while job["boxes"]:
            x0, y0, x1, y1 = job["boxes"][0]
            area = max(x1 - x0, 0) * max(y1 - y0, 0)
            if used and used + area > cap:
                break
            job["boxes"].pop(0)
            used += area
            if area > 0:
                self._trace(front, self.logs, y0, y1 - y0, 1, x0, x1 - x0, 1 << j)
        if not job["boxes"]:
            new = self.logs_h.copy()
            new[j] = job["pose"]
            self.logs_h = new
            self.cur[j] = job["pose"]
            if self.pending[j] and new[j, 7] > 0:
                self.pending[j] = False
            self.live_job = None
        self.rt_rough = True
        return True

    def _frame_times(self, end: bool) -> None:
        """A render's own time on the card (render() calls this as it begins and as it ends)."""
        if not self.rt_timed:
            return
        cu = self.ctx.cp.cuda
        e = cu.Event()
        e.record()
        if end:
            if self.fr_now is not None:
                self.fr_now[1] = e
                self.fr_ev.append(self.fr_now)
                self.fr_now = None
            return
        self._band_times()
        while self.fr_ev and self.fr_ev[0][1].done:
            e0, e1, bands, nst = self.fr_ev.pop(0)
            ms = cu.get_elapsed_time(e0, e1) - sum(cu.get_elapsed_time(a, b) for a, b in bands)
            self.own_ms = ms if self.own_ms is None else max(ms, self.own_ms + 0.05 * (ms - self.own_ms))
            if nst is not None:
                self.fr_cost.append((nst, ms))
                del self.fr_cost[:-4 * FIT_N]
        del self.fr_ev[:-16]
        self.fr_now = [e, None, [], None]

    def _swap_trace(self, logs: np.ndarray) -> None:
        """A finished trace becomes the picture, and its pile the one the gas and the fuel see."""
        MAX_LOGS = self.nslot                            # (the fireplace's own places for logs)
        front = [self.g0, self.g1, self.g2, self.g3, self.g4, self.g5, self.g6]
        self.g0, self.g1, self.g2, self.g3, self.g4, self.g5, self.g6 = self.gback
        self.gback = front
        self.lv_dirty = True
        self.logs_h = np.asarray(logs, np.float32).copy()
        self.logs.set(self.logs_h.reshape(-1))
        for j in range(MAX_LOGS):
            if self.pending[j] and self.logs_h[j, 7] > 0:
                self.pending[j] = False
        # (where sparks pop from: found again only when the pile has changed shape, not as it thins)
        G = self.logs_h
        ref = self.cracks_G
        if ref is None or np.any((G[:, 7] > 0) != (ref[:, 7] > 0)) or float(np.abs(G[:, 0:7] - ref[:, 0:7]).max()) > 0.02 \
                or float(np.abs(G[:, 7] - ref[:, 7]).max()) > 0.006:
            self.crack_job = {"G": G[G[:, 7] > 0].copy(), "l": 0, "pts": []}
            self.cracks_G = G.copy()

    def _retrace_step(self, dt: float) -> None:
        """The pile thins, settles, loses a log, gains one: the pre-pass is traced again behind the picture, a band
        of rows a frame, and swapped in.  Each step moves a log at most a little, so the swaps read as movement."""
        h = self.h
        if self.crack_job is not None and self.rt is None:      # where sparks can pop from, a slice a frame
            # (a sixth of a slice: a whole one was 3 ms of this thread's time, five frames running, and the GPU
            # waits while it is worked out)
            job = self.crack_job
            part, rows = job.get("part", 0), -(-GH // 8)
            job["pts"] += self._crack_slice(job["G"], job["l"], 8, rows * part // 6, rows * (part + 1) // 6)
            job["part"] = (part + 1) % 6
            job["l"] += job["part"] == 0
            if job["l"] >= NL:
                self.cracks = job["pts"] or self.cracks
                self.crack_job = None
            return
        if self.rt is None:
            tgt, cur = self.tgt, self.cur
            alive = (tgt[:, 7] > 0) | (cur[:, 7] > 0)
            far = 0.0
            for j in np.nonzero(alive)[0]:
                if tgt[j, 7] <= 0 or cur[j, 7] <= 0:
                    far = 1.0
                    continue
                e0 = np.linalg.norm(tgt[j, 0:3] - cur[j, 0:3])
                e1 = np.linalg.norm(tgt[j, 0:3] + tgt[j, 6] * tgt[j, 3:6] - cur[j, 0:3] - cur[j, 6] * cur[j, 3:6])
                far = max(far, e0, e1, abs(tgt[j, 7] - cur[j, 7]))
            if far < 4e-4 and not self.rt_rough and self.fuel_t - self.rt_fuel_t < 150.0 and not self.shape_dirty:
                return
            # so many samples a frame, whatever the picture's size; when something is falling, one sample a pixel
            # (it is moving: nobody sees its edges) and twice the work, so it moves in small steps
            fast = far > 0.008
            self.rt_ns = 1 if fast else 4
            rows = max(8, int((0.24e6 if fast else 0.12e6) / (self.w * self.rt_ns)))
            self.rt_frames = -(-h // rows)
            self.rt_rough = fast
            new = tgt.copy()                             # the bodies' own motion: nothing to ease
            self.cur = new
            self._lay_coals(new)
            self.rt = {"row": 0, "G": new.astype(np.float32), "Gg": self.ctx.cp.asarray(new.astype(np.float32).reshape(-1))}
            self.rt_fuel_t = self.fuel_t
            self.shape_dirty = False
            self.shape_mark = True
            return                                       # (its bands from the next frame on)
        rt = self.rt
        if self.rt_timed:                                # (by what a band costs here, to the room this frame has)
            if rt["row"] >= h:                           # (traced: what crept meanwhile first, then the swap below)
                if self._catch_up(rt):
                    return
                rows = 0
            else:
                rows = self._band_rows(rt["row"]) if not rt.get("col") else -1
                if rows == 0:
                    return
                if rows < 0:                             # (8 rows, some columns of them: _band_tile)
                    col = rt.get("col", 0)
                    cols = self._band_tile(rt["row"], col)
                    if cols <= 0:
                        return
                    rows = min(8, h - rt["row"])
                    self._time_trace(self.gback, rt["Gg"], rt["row"], rows, self.rt_ns, col, cols)
                    self.rt_band_at = self.frame
                    rt["col"] = col + cols
                    if rt["col"] < self.w:
                        return                           # (the rest of these rows first)
                    rt["col"] = 0
                else:
                    self._time_trace(self.gback, rt["Gg"], rt["row"], rows, self.rt_ns)
                    self.rt_band_at = self.frame
                if rt["row"] + rows >= h and RT_CATCH:
                    rt["row"] += rows
                    return
        else:
            rows = -(-h // self.rt_frames)
            self._trace(self.gback, rt["Gg"], rt["row"], min(rows, h - rt["row"]), self.rt_ns)
        rt["row"] += rows
        if rt["row"] >= h:
            self._swap_trace(rt["G"])
            self.rt = None
            self._live_trace(True)                       # (what has moved since it began, where it is now)

    def _new_log_pose(self) -> np.ndarray:
        """Where a hand puts the next log (_new_log_place).  On fire-dogs no two lie at the same angle: any, as far
        as both ends still lie on the two bars."""
        g = np.asarray(self._new_log_place(), np.float64).copy()
        side = self.lay_side = -getattr(self, "lay_side", 1.0 if self.rng.uniform() < 0.5 else -1.0)
        if self.fp.get("bed") is not None and not self.fp["across"]:
            # in a basket one laid square across the top makes a wall of the pile, the flames thin at its ends and the
            # room dark (23 Dec): each goes on at an angle, the other way from the last, as far round as it fits
            hw, z0, z1 = self.fp["bed"]
            L, r = float(g[6]), float(g[7])
            most = min(math.radians(46.0), math.asin(min(max((0.5 * (z1 - z0) - 0.014 - r) / (0.5 * L), 0.0), 1.0)))
            if abs(float(g[5])) < math.sin(0.6 * most):
                t = side * most * float(self.rng.uniform(0.7, 1.0))
                c = g[0:3] + 0.5 * L * g[3:6]
                g[3:6] = math.cos(t), 0.0, math.sin(t)
                g[0:3] = c - 0.5 * L * g[3:6]
                g = fp_fit(g, self.fp)
        if self.fp["across"]:
            reach = 2.0 * FIREPLACES[self.fp["name"]]["dogs"]["x"] + 0.06
            t = min(0.45, math.acos(min(1.0, reach / float(g[6])))) * side * float(self.rng.uniform(0.4, 1.0))
            c = g[0:3] + 0.5 * g[6] * g[3:6]
            w = np.array([math.cos(t), 0.0, math.sin(t)])
            g[0:3], g[3:6] = c - 0.5 * g[6] * w, w
        return g

    def _new_log_place(self) -> np.ndarray:
        """Where a hand puts the next log: across two that lie side by side (logpile.where_to_lay)."""
        rng = self.rng
        n = self.fp["new_log"]                           # (the fireplace's own size of log)
        s = self.fp["scale"]
        L, r = float(rng.uniform(*n["length"])), float(rng.uniform(*n["radius"]))
        if s == 1.0:
            return fp_fit(where_to_lay(self.tgt, rng, L, r), self.fp)
        # (where_to_lay's distances are the brick hearth's, and it keeps a log within 14 cm of the middle: a
        # bigger fire's pile is looked at as that many times smaller, and the place found for it scaled back)
        m = [0, 1, 2, 6, 7]
        q = np.asarray(self.tgt, np.float64).copy()
        q[:, m] /= s
        g = where_to_lay(q, rng, L / s, r / s)
        g[m] *= s
        return fp_fit(g, self.fp)

    def _ls_push(self) -> None:
        """The kernels' copy of each log's shape block: its first radius and state from lx, the rest as last set."""
        self.ls_h[:, 0:2] = self.lx_h[:, 0:2]
        self.ls_h[self.lx_h[:, 1] <= 0] = 0.0
        self.ls.set(self.ls_h.reshape(-1))

    def _shape_pad(self) -> float:
        """How far a log's drawn surface can stand outside its capsule (m): the radius that holds all of it (the
        pre-pass looks no wider) and how far its map's axis stands off, less the capsule's radius; the most of
        any log's.  What a box round a log in the picture must allow beyond the capsule (_log_rect, _log_boxes)."""
        L = self.ls_h
        cap = np.maximum(self.tgt[:, 7], self.logs_h[:, 7])
        on = (L[:, 0] > 0) & (cap > 0)
        if not on.any():
            return 0.0
        hold = np.where(L[:, 2] > 0, L[:, 2], 1.02 * L[:, 0]) + np.hypot(L[:, 4], L[:, 5])
        return float(max(np.max((hold - cap)[on]), 0.0))

    def _remap(self, j: int, k: int, u0: float, u1: float) -> None:
        """Slot k's surface map (every patch's heat, wood, char, stage, hold) becomes the part u0..u1 of slot j's."""
        cp = self.ctx.cp
        n = NV * NU
        idx = cp.asarray(np.clip((u0 * NU + (np.arange(NU) + 0.5) * (u1 - u0)).astype(int), 0, NU - 1))
        for arr in (self.fA, self.fA1, self.fB, self.fC, self.fD):
            arr[k * n:(k + 1) * n] = arr[j * n:(j + 1) * n].reshape(NV, NU, 4)[:, idx, :].reshape(-1, 4)

    def _to_bed(self, a, b, half: float, cm3: float) -> None:
        """So much char lands on the bed under the line a..b (and `half` to each side of it): a piece of a log
        gone in whole.  By the bed's in-tray, as the flakes and blocks do."""
        if cm3 <= 0.0:
            return
        a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
        t = (np.arange(24) + 0.5) / 24.0
        o = self.rng.uniform(-1.0, 1.0, (24, 2)) * half
        x = a[0] + t * (b[0] - a[0]) + o[:, 0]
        z = a[2] + t * (b[2] - a[2]) + o[:, 1]
        bx = np.clip(((x - BED[0]) / BED[2] * BW).astype(int), 3, BW - 4)
        bz = np.clip(((z - BED[1]) / BED[3] * BD).astype(int), 3, BD - 4)
        inc = np.zeros(BW * BD, np.float32)
        np.add.at(inc, bz * BW + bx, cm3 * 1e-6 / BED_CELL / 24.0)
        self.bin[:BW * BD] += self.ctx.cp.asarray(inc)
        self.bed_whole += cm3

    def _cut_end(self, j: int, u0: float, u1: float, cm3: float = 0.0) -> None:
        """Log j is only its part u0..u1 from now: an end burnt away (nothing left of it), or broken off and gone
        into the bed (cm3 of char, under where it was)."""
        g = self.tgt[j].copy()
        L = float(g[6])
        if cm3 > 0.0:
            s0, s1 = (0.0, u0 * L) if u0 > 0 else (u1 * L, L)
            self._to_bed(g[0:3] + s0 * g[3:6], g[0:3] + s1 * g[3:6], float(g[7]), cm3)
        self._remap(j, j, u0, u1)
        g[0:3] = g[0:3] + u0 * L * g[3:6]
        g[6] = L * (u1 - u0)
        self.pile.put(j, g)
        self.tgt[j] = g
        self.split_t[j] = self.fuel_t
        self.knock.add(j)

    def _split(self, j: int, k: int, u: int) -> None:
        """Log j has burnt through at section u: it is two logs now, in places j and k."""
        g = self.tgt[j].copy()
        cut = (u + 0.5) / NU
        gap = 0.004                                      # (what crumbled away at the break: char, into the bed)
        a, b = g.copy(), g.copy()
        a[6] = g[6] * cut - gap
        b[0:3] = g[0:3] + (g[6] * cut + gap) * g[3:6]
        b[6] = g[6] * (1.0 - cut) - gap
        z = self.shape_h[j]
        at = g[0:3] + g[6] * cut * g[3:6]
        self._to_bed(at - gap * g[3:6], at + gap * g[3:6], float(z[5]), float(z[11]) * 2.0 * gap / max(float(g[6]), 1e-6))
        self._remap(j, k, cut + gap / g[6], 1.0)
        self._remap(j, j, 0.0, cut - gap / g[6])
        self.lx_h[k] = self.lx_h[j]
        self.ls_h[k] = self.ls_h[j]
        self.lx.set(self.lx_h.reshape(-1))
        self.pile.put(j, a)
        self.pile.put(k, b)
        self.tgt[j], self.tgt[k] = a, b
        self.knock.update((j, k))
        self.shape_h[k] = self.shape_h[j]
        self.split_t[j] = self.split_t[k] = self.fuel_t
        self.next_pop = min(self.next_pop, 0.0) - 0.2    # it goes with a crack and a burst of sparks
        log.info("log_fire: a log breaks in two (%.0f + %.0f cm)", 100 * a[6], 100 * b[6])

    def _put_log(self, j: int, K: dict, pose: np.ndarray) -> None:
        """A fresh log goes on, in slot j, to lie as `pose`: cold, with its moisture; it comes down onto the pile."""
        r = float(pose[7])
        # (a hand brings it in from the room, from above the top of this fireplace's picture: logpile.Pile.lay)
        self.pile.lay(j, pose, lift=self.fp["view_h"] - self.fp["floor_at"] + 0.30)
        self.tgt = self.pile.poses()
        cp = self.ctx.cp
        fa = np.zeros((NV, NU, 4), np.float32)
        fa[..., 1] = 1.0
        fa[..., 3] = float(K["F_MOIST"])
        fc = np.zeros((NV, NU, 4), np.float32)
        fc[..., 3] = 1.0
        n = NV * NU
        self.fA[j * n:(j + 1) * n] = cp.asarray(fa.reshape(-1, 4))
        self.fA1[j * n:(j + 1) * n] = cp.asarray(fa.reshape(-1, 4))
        self.fB[j * n:(j + 1) * n] = 0.0
        self.fC[j * n:(j + 1) * n] = cp.asarray(fc.reshape(-1, 4))
        fd = np.zeros((NV * NU, 4), np.float32)
        fd[:, 1] = 1.0
        self.fD[j * n:(j + 1) * n] = cp.asarray(fd)
        self.shape_h[j] = 0.0
        self.ls_h[j] = 0.0
        self.knock.update(k for k in range(self.nslot) if self.lx_h[k, 1] > 0)   # (a log coming down jolts the pile)
        self.lx_h[j] = (r, 1.0, 0.0, 0.0)
        self.lx.set(self.lx_h.reshape(-1))
        self.pending[j] = True
        self.last_add = self.fuel_t
        self.next_pop = min(self.next_pop, 0.0) - 0.25   # it lands in a shower of sparks

    def _publish(self) -> None:
        """What the fire is doing now, for whoever follows it (its sound): the renderer carries live_state in the
        session's summary as scene_state.  power: the flames against this fire burning well as it was laid
        (0 to about 1.2; smoothed over half a minute of burning); flare: 1 when a log goes on or one breaks in
        two, dying away over about ten seconds; logs: how many are on; flames: the gas the logs give off now (what the
        flames are made of, smoothed over half a minute of burning) against the brick hearth's at its default size
        burning well as laid (HEARTH_GAS): the fire's size as the sound should follow it, whatever the fireplace."""
        now = time.monotonic()
        n = int((np.asarray(self.tgt)[:, 7] > 0).sum()) if self.tgt is not None else 0
        was = getattr(self, "_pub_n", None)
        if was is not None and n > was:
            self._flare_at = now
        self._pub_n = n
        at = getattr(self, "_flare_at", None)
        flare = 0.0 if at is None else math.exp(-(now - at) / 3.5)
        self.live_state = {"power": round(float(min(max(getattr(self, "flame_level", 1.0), 0.0), 1.2)), 3),
                           "flare": round(flare if flare > 0.02 else 0.0, 3), "logs": n,
                           "flames": round(float(getattr(self, "flame_now", 0.0)) / HEARTH_GAS, 3)}

    def _fit_hz(self, hz: float, held: bool, dt: float, k: float = 1.0) -> float:
        """Physics steps a second: as many as asked for (`hz`), or as many as this card affords, by measuring.
        The fire used to find out by being held to every second frame, and its default was set for the slower
        card (owner, 22-23 Dec: "it's at 30fps again"; "this pattern of fucking the physics to meet the compute
        budget clearly isn't the right answer").  Now it times itself: its first half second at FIT_FLOOR_HZ, the
        next at 60 more (while it fades in), which gives what a step costs here and what the picture costs; then
        the highest rate, by 60s, whose cost is within FIT_START of what the renderer allows this scene less
        FIT_HEAD_MS (allow_ms, which layers.py sets on the plug-in; 0.7 of a frame until it has).  After that it
        keeps the measure up, as the renderer counts it (cost_ms, also from layers.py: its own call's time, a
        little more than the card's): over the allowance less FIT_HEAD_MS, 60 fewer; a rate up that would fit
        with FIT_UP_MS more to spare for FIT_UP_S, 60 more (a fire burnt down; other work in the frame gone).
        `k`: the gas's seconds in a real second.  A render not timed (the pile in this process: the tools): as
        before, by being held."""
        if not getattr(self, "rt_timed", False):
            return self._fit_hz_held(hz, held, dt)
        st = self.__dict__.setdefault("_fit", {})
        if st.get("style") != self.fp["name"]:
            st.clear()
            st.update(style=self.fp["name"], hz=FIT_FLOOR_HZ, phase=0, b=None, wall=0.0, at=0.0, ok=None, gap=0.0)
            del self.fr_cost[:]
            self.fitting = True                          # (measuring itself: layers.py doesn't judge these renders)
        st["wall"] += dt
        now = st["wall"]
        if hz <= FIT_FLOOR_HZ:
            self.fitting = False
            return hz
        if _AHEAD.get("busy") or now < 0.4 or getattr(self, "long_frames", 0) > 0:
            # (kernels compiling; the first renders; the renders after a rebuild: not its cost)
            del self.fr_cost[:]
            return min(st["hz"], hz)
        n_of = lambda r: min(2 * MAX_SUB, max(1, int(math.ceil(self.dt_frame * k * r - 1e-6))))
        cur = min(st["hz"], hz)
        n = n_of(cur)
        ms = [c for m, c in self.fr_cost if m == n][-FIT_N:]
        if len(ms) < FIT_N:
            return cur
        med = float(np.median(ms))
        # (of the stream's full frame: when the stream itself is at half rate the renderer allows twice as much,
        # and taking that would keep it there)
        allow = min(float(getattr(self, "allow_ms", 0.0) or 0.0) or 700.0 * self.dt_frame, 800.0 * self.dt_frame)
        if st["phase"] == 0:                             # measured at the floor: now one rate up
            st.update(c0=med, n0=n, phase=1, hz=min(hz, cur + 60.0))
            del self.fr_cost[:]
            return st["hz"]
        if st["phase"] == 1:                             # ... a step's cost, the picture's, and the rate that fits
            st["b"] = max((med - st["c0"]) / max(1, n - st["n0"]), 0.05)
            a = med - st["b"] * n
            r = hz
            while r > FIT_FLOOR_HZ and a + st["b"] * n_of(r) > FIT_START * (allow - FIT_HEAD_MS):
                r -= 60.0
            st.update(hz=max(r, FIT_FLOOR_HZ), phase=2, at=now, ok=None)
            self.fitting = False
            del self.fr_cost[:]
            log.info("log_fire: on this card the picture costs %.1f ms and a physics step %.2f: %.0f steps a "
                     "second (%.1f ms of the %.1f allowed)", a, st["b"], st["hz"], a + st["b"] * n_of(st["hz"]), allow)
            return st["hz"]
        cm = getattr(self, "cost_ms", None)
        if cm is not None and now - st["at"] > 3.0 and not held:      # (the renderer's count against the card's)
            st["gap"] += 0.1 * (min(max(float(cm) - med, 0.0), 3.0) - st["gap"])
        cost = med + st["gap"]
        if cost > allow - FIT_HEAD_MS and cur > FIT_FLOOR_HZ and now - st["at"] > 2.0:
            st.update(hz=max(cur - 60.0, FIT_FLOOR_HZ), at=now, ok=None)
            del self.fr_cost[:]
            log.info("log_fire: %.1f ms a render against %.1f allowed: physics at %.0f steps a second", cost, allow,
                     st["hz"])
        elif cur < hz and cost + st["b"] * (n_of(cur + 60.0) - n) <= allow - FIT_HEAD_MS - FIT_UP_MS:
            if st["ok"] is None:
                st["ok"] = now
            elif now - st["ok"] >= FIT_UP_S and now - st["at"] >= FIT_UP_S:
                st.update(hz=min(cur + 60.0, hz), at=now, ok=None)
                del self.fr_cost[:]
                log.info("log_fire: %.1f ms a render of %.1f allowed: room for physics at %.0f steps a second",
                         cost, allow, st["hz"])
        else:
            st["ok"] = None
        return min(st["hz"], hz)

    def _fit_hz_held(self, hz: float, held: bool, dt: float) -> float:
        """Physics steps a second, as many as asked for (`hz`) or as this card can afford.  The renderer holds a
        scene that costs too much to every second frame (`held`: a render then covers two frames' time), and a
        fire at half the frame rate is worse to watch than one with coarser physics (owner, 21 Dec: "why are we
        at 30fps now?"; on the P4000 a frame at 240 steps a second costs 11.5 ms against the 11.7 allowed).  So:
        held for a second, it takes 60 fewer steps a second, down to 120, and the renderer brings it back to
        every frame once that is cheap enough; still held four seconds later, 60 fewer again.  After a minute at
        every frame it tries 60 more once (what held it may have been a passing thing: a pile settling); if that
        is held again within twenty seconds it goes back down and stays.  Another fireplace starts afresh."""
        st = self.__dict__.setdefault("_hz", {})
        if st.get("style") != self.fp["name"]:
            st.clear()
            st.update(style=self.fp["name"], cap=None, wall=0.0, at=-1e9, free=0.0, since=None, tried=0)
        st["wall"] += dt
        now, cap = st["wall"], st["cap"]
        if now < FIT_HZ_GRACE or _AHEAD.get("busy"):   # (kernels compiling hold frames: not the fire's own cost)
            held = False
        eff = hz if cap is None else min(hz, cap)
        if held:
            st["free"] = now
            if st["since"] is None:
                st["since"] = now
            if eff > FIT_HZ_MIN and now - st["since"] >= 1.0 and now - st["at"] >= 4.0:
                if st["tried"] == 1 and now - st["at"] < 20.0:
                    st["tried"] = 2                      # (the try at more did not hold: no more tries)
                eff = st["cap"] = eff - 60.0
                st["at"] = now
                if eff < 119.0:                          # (one step a frame: the second time it is needed, it stays)
                    st["low"] = st.get("low", 0) + 1
                log.info("log_fire: held to every second frame: physics at %.0f steps a second", eff)
        else:
            st["since"] = None
            if st["tried"] == 1 and now - st["at"] > FIT_HZ_BACK_S:
                st["tried"] = 0                          # (it held: it may try again)
            if cap is not None and cap < hz and st["tried"] == 0 and now - st["free"] > FIT_HZ_BACK_S and now - st["at"] > FIT_HZ_BACK_S \
                    and not (cap < 119.0 and st.get("low", 0) >= 2):
                eff = st["cap"] = cap + 60.0
                st["tried"], st["at"] = 1, now
                log.info("log_fire: a minute at every frame: trying physics at %.0f steps a second", eff)
        return eff

    def _kindle(self) -> None:
        """The fire is sagging or all but out and there is wood to burn: it is raked together and lit again in the
        middle.  Over twenty seconds of fuel (_kindle_step), so the bed's glow grows and never appears in a frame."""
        self.kindle_to, self.kindle_at = 0.85, 0.0

    def _kindle_step(self, dtk: float) -> None:
        to, at = getattr(self, "kindle_to", 0.0), getattr(self, "kindle_at", 0.0)
        if to <= at:
            return
        a = min(to, at + 0.85 * max(dtk, 0.0) / 20.0)
        cp = self.ctx.cp
        x = (np.arange(BW) + 0.5) / BW * BED[2] + BED[0]
        z = (np.arange(BD) + 0.5) / BD * BED[3] + BED[1]
        g = cp.asarray(np.exp(-(x[None, :] / 0.16) ** 2 - (z[:, None] / 0.10) ** 2).astype(np.float32))
        b = self.bed.reshape(BD, BW, 4)
        b[..., 0] = cp.maximum(b[..., 0], a * g)
        b[..., 1] = cp.maximum(b[..., 1], a / 0.85 * g)
        b[..., 2] *= 1.0 - 0.7 * g * (a - at) / 0.85
        self.kindle_at = a
        if a >= to:
            self.kindle_to = self.kindle_at = 0.0

    def _crumble(self, dt: float) -> None:
        """A spent piece going into the bed: thinner each frame for CRUMBLE_S, then gone (its char is the bed's)."""
        for j in list(self.crumble):
            c = self.crumble[j]
            c[0] += dt
            f = min(c[0] / CRUMBLE_S, 1.0)
            r = c[1] * (1.0 - f * f * (3.0 - 2.0 * f))
            self.ls_h[j, 3] = min(f * f * (3.0 - 2.0 * f), 0.98)         # (drawn sinking: its surface, by the map)
            if f >= 1.0 or r < 0.004:
                del self.crumble[j]
                self.pile.remove(j)                      # (what lay on it comes down by itself)
                self.tgt[j, 7] = 0.0
                self.lx_h[j] = 0.0
                self.lx.set(self.lx_h.reshape(-1))
                self.next_pop = min(self.next_pop, 0.0) - 0.15
            else:
                self.pile.set_radius(j, r)
                self.tgt[j, 7] = r

    @staticmethod
    def _breadth(G, on) -> float:
        """How broad the fire is, metres: the diameter of the disc that the logs on it lie as far from their middle
        as (seen from above, each log by its bark); 0 with none."""
        pts, w = [], []
        for j in on:
            for t in (0.1, 0.3, 0.5, 0.7, 0.9):
                pts.append((G[j, 0] + t * G[j, 6] * G[j, 3], G[j, 2] + t * G[j, 6] * G[j, 5]))
                w.append(G[j, 7] * G[j, 6])
        if not pts or sum(w) <= 0.0:
            return 0.0
        pts, w = np.asarray(pts, np.float64), np.asarray(w, np.float64)
        c = (pts * w[:, None]).sum(0) / w.sum()
        return 2.0 * math.sqrt(2.0) * math.sqrt(float((w * ((pts - c) ** 2).sum(1)).sum() / w.sum()))

    def _gov_resize(self) -> None:
        """Fire size has moved: the heights the governor goes by (the level it holds, what it has summed towards
        learning it, its running average) move with it, or it would bring the fire back to the size it learnt at."""
        if self.size_rel != self.gov_size:
            r = self.size_rel / self.gov_size
            self.gov_f, self.gov_sum = self.gov_f * r, self.gov_sum * r
            if self.gov_ref is not None:
                self.gov_ref *= r
            self.gov_size = self.size_rel

    def _fuel_tick(self, K: dict, add: bool) -> None:
        """About once a second: read what the logs are doing, and decide the slow things: how thin each has
        burnt, which is spent and falls into the bed, how the rest settle, whether a new log goes on."""
        MAX_LOGS = self.nslot                            # (the fireplace's own places for logs)
        S = self.fs_pin.reshape(MAX_LOGS + 1, 16).copy()    # (as lf_fsum found them a frame ago: see _advance)
        self.fsum_h = S
        Z = self.shape_h = self.fs2_pin.reshape(MAX_LOGS, FS2).copy()          # (each log's shape: lf_fsum, with them)
        G = self.tgt
        self.drop_j = -1
        if float(Z[:, 7].max()) > 5e-4:                  # a surface has moved half a millimetre: the picture is owed
            self.shape_dirty = True
        if float(Z[:, 12].sum()) > 4.0:                  # blocks of char have dropped off: heard, and seen
            self.next_pop = min(self.next_pop, 0.0) - 0.1
        # what the kernels are told of each log: the radius that holds all of it (the pre-pass looks no wider),
        # and whether it has just been knocked (its loose char falls: for one tick)
        for j in range(MAX_LOGS):
            if self.lx_h[j, 1] > 0 and j not in self.crumble:
                self.ls_h[j, 2] = float(Z[j, 0]) + 0.001 if Z[j, 0] > 0 else 0.0
                self.lx_h[j, 1] = 2.0 if j in self.knock else 1.0
        self.knock.clear()
        self.lx.set(self.lx_h.reshape(-1))
        live = [j for j in range(MAX_LOGS)
                if self.lx_h[j, 1] > 0 and not self.pending[j] and self.logs_h[j, 7] > 0 and G[j, 7] > 0]

        def breaks(j):                                   # spent: it crumbles, and what is left goes into the bed
            # ... over a second or two, not between one frame and the next (owner, 21 Dec: "in a weird sudden
            # clumsy way"): it sinks into itself as _crumble thins it, and whatever lay on it comes down with it
            self.drop_j = j                              # (its char is the bed's from now, under where it lies)
            self.crumble[j] = [0.0, float(G[j, 7])]
            g = G[j]
            self._to_bed(g[0:3], g[0:3] + g[6] * g[3:6], float(g[7]), float(Z[j, 10] + Z[j, 11]))
            self.lx_h[j, 1] = 3.0                        # (lf_fuel: its patches do no more)
            self.lx.set(self.lx_h.reshape(-1))
            self.knock.update(k for k in range(MAX_LOGS) if self.lx_h[k, 1] > 0 and k != j)

        # A log does not burn evenly: where the fire is hottest it necks, and where it has all but burnt through it
        # breaks in two.  The halves are logs of their own from then on (each keeps its half of the surface map)
        # and fall as the pile lets them.  A log that is spent (a stick of charcoal: that does not hold together)
        # goes the same way, in two, then each half again, and only the short ends crumble into the bed: a log
        # leaves the fire in pieces, over minutes, not all at once.  One break or crumble a tick.
        free = [j for j in range(MAX_LOGS) if self.lx_h[j, 1] <= 0 and self.cur[j, 7] <= 0 and self.logs_h[j, 7] <= 0
                and G[j, 7] <= 0]
        sec, busy = None, any(self.pending)
        busy = busy or bool(self.crumble)
        # What holds a log together is its wood: char is weak and cracked through (it counts a quarter).  Where
        # least holds it, it parts, and each part is a log of its own; a part with nothing left to hold it goes
        # into the bed.  All read from the log's own map (lf_fsum, Z): where it necks is where it burnt most.
        for j in live:
            if j in self.crumble:
                continue
            z = Z[j]
            if z[1] <= 0:                                # (not yet read: a log just put on, a part just made)
                continue
            L = float(G[j, 6])
            since = self.fuel_t - self.split_t[j]
            quiet = self.drop_j < 0 and not busy
            g0, g1 = int(z[8]), int(z[9])
            if quiet and g0 + g1 >= 2 and since >= 20.0:          # an end has burnt away: it is no part of the body
                if (NU - g0 - g1) * L / NU < 0.05:
                    breaks(j)
                else:
                    self._cut_end(j, g0 / NU, 1.0 - g1 / NU)
                busy = True
                continue
            hold, neck, u = float(z[6]), float(z[4]), int(z[3])
            # nothing holds it; or it is a stick; or a shell (most of what stood inside its outline has gone);
            # or it is a coal (no longer than it is thick, and char through): each of those is the bed's, not a log
            thick = max(0.07, 1.6 * float(G[j, 7]))
            spent = hold < 0.007 or float(z[2]) < 0.012 or float(z[2]) < 0.5 * float(z[0])                 or (L < thick and float(z[14]) > 0.5)
            parts = spent or neck < 0.008 or (neck < 0.016 and neck < K["F_BREAK"] * hold)
            if quiet and parts and not spent and L >= 0.12 and since >= 120.0:
                cut = (u + 0.5) / NU
                share = min(cut, 1.0 - cut)
                stub = share * L < thick + 0.02          # (the shorter part would be a coal: it goes into the bed)
                if len(free) > 1 and not stub:
                    self._split(j, free[0], u)
                    busy = True                          # (one a tick)
                    continue
                if stub or neck < 0.005:                 # ... as it does when there is no place for another body
                    self._cut_end(j, 0.0 if cut >= 0.5 else cut, cut if cut >= 0.5 else 1.0, float(z[10] + z[11]) * share)
                    busy = True
                    continue
            if spent:
                if quiet and since >= 60.0:
                    breaks(j)
                    busy = True
                continue
            # The pile's capsule: the round that fits what is left of the log.  Its radius: between the log's mean
            # girth and its fullest (it rests on where it is fullest; a capsule cannot taper, so not all the way).
            # Its middle: where that round is centred, which for a log burnt flat underneath is above the axis it
            # was laid on; the map's axis is held that far below the capsule's (so what is left of the log lies on
            # what it lies on, and does not hang over it).  Handed on 2 mm at a time: a pile slumps in steps.
            r = 0.5 * float(z[1] + z[2])
            if abs(r - G[j, 7]) > 2e-3 or abs(float(z[15]) + self.ls_h[j, 4]) > 2e-3 or abs(float(z[16]) + self.ls_h[j, 5]) > 2e-3:
                G[j, 7] = r
                self.pile.set_radius(j, r)
                self.ls_h[j, 4:6] = (-float(z[15]), -float(z[16]))
                self.shape_dirty = True                  # (the drawn log has moved on its body: the whole trace's)
        left = sum(float(self.lx_h[j, 0]) ** 2 * float(G[j, 6]) * (1.0 if self.pending[j] else float(S[j, 0]) ** 2)
                   for j in range(MAX_LOGS) if self.lx_h[j, 1] > 0 and G[j, 7] > 0)
        self.wood_left = left / max(self.wood_full, 1e-9)
        slots = [j for j in range(MAX_LOGS) if self.lx_h[j, 1] <= 0 and self.cur[j, 7] <= 0 and self.logs_h[j, 7] <= 0]
        # When the next log goes on, by what a person watches: the flames.  The gas the logs are giving off (what
        # the flames are made of), smoothed over half a minute, against what this fire gave as it was laid (a full
        # pile burning well: the most of its first two minutes).  When it has died back to F_ADD_AT of that, and
        # there is still fire to light a log from (the bed glowing or a log alight), and room for it (a slot, and
        # the pile not already nearly a full one), and the last one has caught, one goes on.
        gas = sum(float(S[j, 3]) * float(G[j, 7]) * float(G[j, 6]) for j in live)
        dtk = max(self.fuel_t - self.tick_t, 0.0) if self.tick_t is not None else None
        self.tick_t = self.fuel_t
        bnow = self._breadth(G, live)                    # (the fire's breadth follows its logs, over a minute of fuel)
        if bnow:
            self.breadth += (bnow - self.breadth) * (1.0 - math.exp(-(dtk or 0.0) / 60.0))
        self.flame_now = gas if dtk is None else self.flame_now + (gas - self.flame_now) * (1.0 - math.exp(-dtk / max(30.0, 6.0 * dtk)))
        self.ticks = getattr(self, "ticks", 0) + 1 if dtk is not None else 0      # (readings so far: see the peak)
        if self.fuel_t < 120.0 or dtk is None or self.ticks < 6:
            self.flame_peak = max(self.flame_peak, self.flame_now, 1e-9)
        self.flame_level = self.flame_now / self.flame_peak
        if dtk is None:
            self.draw = 1.0
        else:
            to = (GOV_GAS.get(self.fp.get("name"), GOV_GAS["hearth"]) * HEARTH_GAS * self.vig_rel / max(self.flame_now, 1e-6)) ** DRAW_POW.get(self.fp.get("name"), 1.5)
            self.draw += (min(max(to, DRAW_MIN), DRAW_MAX.get(self.fp.get("name"), 2.6)) - self.draw) * (1.0 - math.exp(-dtk / DRAW_S))
        fresh = (any(S[j, 0] > 0.9 and S[j, 6] < 0.2 for j in live) and self.fuel_t - self.last_add < 900.0) \
            or any(self.pending)
        alight = float(S[MAX_LOGS, 3]) >= 0.03 or any(S[j, 6] >= 0.05 for j in live)
        # ... and room: a person does not build a fire up past how it was laid.  The logs on it now, by their bulk
        # as drawn (charred through or not: a body takes its room, shades the bed and smothers until it has gone),
        # and how many pieces.  With the flames low and no room, the poker goes in instead (below).
        on = [j for j in range(MAX_LOGS) if self.lx_h[j, 1] > 0 and G[j, 7] > 0 and j not in self.crumble]
        bulk = sum(float(G[j, 7]) ** 2 * float(G[j, 6]) for j in on)
        if getattr(self, "bulk_full", None) is None or dtk is None:      # (the fire as laid: the first reading)
            self.bulk_full, self.laid_n, self.last_poke = max(bulk, 1e-9), len(on), -1e9
        self.bulk_on = bulk / self.bulk_full
        # (a log that will not catch holds the next one back a quarter of an hour, but not from a fire short of its gas:
        # a grate went from 0.6 of its gas to 0.1 waiting for one: 23 Dec)
        short = self.flame_now < GOV_ADD * GOV_GAS.get(self.fp.get("name"), GOV_GAS["hearth"]) * HEARTH_GAS * self.vig_rel
        if fresh and short and not any(self.pending) and self.fuel_t - self.last_add > COLD_LOG_S:
            fresh = False
        # On bars every log lies across them, so added logs stack: never a wall.  Too high (its top
        # over its base, against TALL x the logs' mean thickness) and nothing goes on till it has burnt down.
        tall = False
        if (self.fp["across"] or self.fp.get("bed") is not None) and len(on) > 1:
            cy = [float(G[j, 1] + 0.5 * G[j, 6] * G[j, 4]) for j in on]
            rr = [float(G[j, 7]) for j in on]
            tall = max(c + r for c, r in zip(cy, rr)) - min(c - r for c, r in zip(cy, rr)) > TALL * 2.0 * sum(rr) / len(rr)
        room = self.bulk_on < 1.0 and len(on) < self.laid_n + 2 and not tall
        # The governor (owner, 22 Dec: "variation but which is broadly in equilibrium overtime").  Each fire has a
        # level it is meant to stand at: 0.7 of how high its flames stood over its logs in its first ten minutes as
        # laid (a settled fire stands under a fresh full pile; the brick hearth settles at 0.7 by itself).  The
        # flames over the logs now (the top of the lit gas in the sheets, less the pile's top, as long_burn reads
        # the picture), averaged over five minutes of fuel, drive one slow multiplier on how fast the wood gives
        # its gas (_advance: the pyrolysis rate and the gas drawn, together, so wood is used as flame is made): up
        # when the fire sags, down when it over-burns, 0.6 to 3, e-fold in eight minutes, nothing inside 15 %.
        cpx = self.ctx.cp
        st = self.s[0].reshape(NL, GH, GW, 4)
        lit = np.nonzero(cpx.asnumpy(((st[..., 2] > 0.55) & (st[..., 3] > 0.03)).sum(axis=(0, 2))) >= 3)[0]
        ftop = (1.0 - (float(lit[0]) + 0.5) / GH) * float(self.box[1]) if len(lit) else 0.0
        bk = [float(G[j, 7]) ** 2 * float(G[j, 6]) for j in on]
        ptop = sum(b * (float(G[j, 1] + 0.5 * G[j, 6] * G[j, 4]) + float(G[j, 7])) for b, j in zip(bk, on)) / max(sum(bk), 1e-9)
        over = max(ftop - ptop, 0.0)
        if getattr(self, "gov", None) is None or dtk is None:
            self.gov, self.gov_f, self.gov_ref, self.gov_sum, self.gov_n = 1.0, over, None, 0.0, 0
            self.gov_size = self.size_rel
        else:
            self._gov_resize()
            self.gov_f += (over - self.gov_f) * (1.0 - math.exp(-dtk / max(GOV_AVG_S, 3.0 * dtk)))
            if self.gov_ref is None:
                if self.fuel_t >= 120.0:
                    self.gov_sum, self.gov_n = self.gov_sum + over, self.gov_n + 1
                if self.fuel_t >= (120.0 if GOV_REF_AT.get(self.fp.get("name")) else 600.0) and self.gov_n >= 3:
                    self.gov_ref = max(GOV_KEEP_AT.get(self.fp.get("name"), GOV_KEEP) * self.gov_sum / self.gov_n,
                                       GOV_FLOOR.get(self.fp.get("name"), 0.10) * getattr(self, "size_rel", 1.0), 0.03)
                    if GOV_REF_AT.get(self.fp.get("name")):
                        self.gov_ref = max(GOV_REF_AT[self.fp["name"]] * getattr(self, "size_rel", 1.0), 0.03)
            if K["F_ADD_AT"] > 0 and self.fuel_t >= 20.0:
                hold = GOV_GAS.get(self.fp.get("name"), GOV_GAS["hearth"]) * HEARTH_GAS * self.vig_rel
                err = 1.0 - self.flame_now / max(hold, 1e-9)
                if self.gov_ref is not None and self.gov_f > GOV_TALL * self.gov_ref:
                    err = min(err, 0.0 if err > GOV_BAND else 1.0 - self.gov_f / (GOV_TALL * self.gov_ref))
                if abs(err) > GOV_BAND:
                    self.gov = min(max(self.gov * math.exp(min(dtk, 60.0) / (GOV_GAS_UP_S.get(self.fp.get("name"), 40.0) if err > 0 else GOV_GAS_DOWN_S)
                                                           * min(max(err, -1.0), 1.0)), GOV_LOW), GOV_MAX_AT.get(self.fp.get("name"), 2.5))
        # A fire that sags (its flames, over five minutes, under 0.6 of its level) is raked together and lit from
        # its bed (below); a log is not put on a dying fire, which smothers it, unless its wood is nearly gone.
        # (by the gas since 23 Dec: a grate at 0.4 of its gas, its new logs lying cold on it, still had one tall tongue)
        hold = GOV_GAS.get(self.fp.get("name"), GOV_GAS["hearth"]) * HEARTH_GAS * self.vig_rel
        sag = self.fuel_t > 300.0 and self.flame_now < GOV_SAG * hold
        # (... or by its gas: one thin tongue can stand as high as a full fire's flames.  The Victorian, 22 Dec: at
        # 6 % of its gas for forty minutes, its flames read 0.2 m and nothing was done)
        dying = self.fuel_t > 300.0 and self.flame_level < DYING_AT
        sulk = False
        self._kindle_step(dtk or 0.0)
        low = K["F_ADD_AT"] > 0 and (self.flame_level < K["F_ADD_AT"] or self.flame_now < GOV_ADD * hold or self.wood_left < GOV_WOOD) and alight and not fresh \
            and self.fuel_t - self.last_add > 300.0
        # (a sagging fire gets its log while it has under 0.7 of its wood: at 0.45 a hearth sat at a sixth of its
        # flame for twenty minutes, raked and waiting: gate.py, 22 Dec)
        auto = low and room and self.wood_left < 0.8 and (not sag or self.wood_left < 0.7)
        # (... or by its wood, ADD_WOOD_AT: left till its flames fell to F_ADD_AT, a small basket had 8 % of its wood
        # when the log went on, which then took a quarter of an hour to catch on a dwindling fire: 22 Dec evening)
        if K["F_ADD_AT"] > 0 and self.wood_left < ADD_WOOD_AT.get(self.fp.get("name"), 0.0) and room and alight \
                and not fresh and self.fuel_t - self.last_add > 300.0:
            auto = True
        crowded = low and not room and not sulk and self.fuel_t - self.last_poke > 300.0
        add = self.add_req
        want = add or auto
        if K["F_ADD_AT"] > 0 and (live or slots) and (
                (float(S[MAX_LOGS, 3]) < 0.03 and all(S[j, 6] < 0.05 for j in live) and self.fuel_t - self.last_kindle > 600.0)
                or ((sag or dying) and self.fuel_t - self.last_kindle > 300.0)):
            self._kindle()
            self.last_kindle = self.fuel_t
        if (crowded or (want and not slots)) and self.drop_j < 0 and not any(self.pending) and not self.crumble:
            self.last_poke = self.fuel_t
            # no room: the poker goes in first, and the most burnt log is broken up into the bed
            # (asked for: whatever is well burnt will do; and with eight sound logs on, the hearth is full)
            old = [j for j in live if G[j, 7] > 0 and S[j, 0] < (0.7 if add else 0.45)]
            if old:
                breaks(min(old, key=lambda j: S[j, 0]))
            elif add:
                log.info("log_fire: no log goes on: the hearth is full of sound wood")
                self.add_req = False
        if want and slots and not any(self.pending):
            self.why_add = "asked for" if add else ("flames at %.0f%% of a full fire's, wood %.0f%%, logs %.0f%% of the fire as laid, governor %.2f"
                                                    % (100 * self.flame_level, 100 * self.wood_left, 100 * self.bulk_on, self.gov))
            log.info("log_fire: a log goes on (%s)", self.why_add)
            self._put_log(slots[0], K, self._new_log_pose())
            self.add_req = False
            if K["F_ADD_AT"] > 0 and self.fuel_t - self.last_kindle > 120.0:
                self._kindle()
                self.last_kindle = self.fuel_t
        self.tgt = self.pile.poses()
        self.jet_cand = [(float(S[j, 8]), int(S[j, 11]), float(S[j, 9]), float(S[j, 10]), float(S[j, 12]), float(S[j, 13]))
                         for j in range(MAX_LOGS) if S[j, 8] > 0.25]
        glow = float(S[MAX_LOGS, 3]) * 6.0 + float(sum(S[j, 4] for j in range(MAX_LOGS))) / 6.0 * 3.0
        self.emb_level = min(max(0.15 + glow, 0.15), EMBER_LEVEL_MAX)

    def _ramp(self, warmth: float, gamma: float = 0.62) -> None:
        key = (round(float(warmth), 3), round(float(gamma), 2))
        if key != self.lut_key:
            self.lut_key = key
            self.lut.set(fire_ramp(0.64 - 0.45 * key[0], key[1]))

    def _knobs(self, p: dict) -> dict:
        """The gas's constants now: TUNE, with each setting the owner has moved off its default."""
        K = dict(TUNE)
        K.update(self.fp["tune"])                        # (the fireplace's flue)
        for k, (c, _lo, _hi, _label) in KNOBS.items():
            v = float(p[k])
            if abs(v - self.params[k]["default"]) > 1e-6:
                K[c] = v
        return K

    # ------------------------------------------------------------------ simulation
    def _advance(self, p: dict, dt: float, draw: bool = True) -> None:
        P, I = self.Ph, P_IDX
        DOM_W, DOM_H, X0, CELL, ZL = self.box             # (the fireplace's own gas box: fire_box)
        MAX_LOGS = self.nslot                            # (the fireplace's own places for logs)
        K = self._knobs(p)
        e = _clamp01(p["energy"])
        size = _clamp01(p["fire_size"])
        dtr = dt * max(float(p["speed"]), 0.0)          # real time (x the Speed setting)
        # the flames' own clock: the gas, its smoke, its swirls.  A fire pulses by its size (~1.5 / sqrt(width) Hz:
        # Cetegen & Ahmed 1993, NIST), so a small fire's clock runs quicker and a great one's slower
        wide = max(float(getattr(self, "breadth", CLOCK_D)) * (0.45 + 0.75 * size) / 0.825, 0.05)
        dts = dtr * K["CLOCK"] * min(max(math.sqrt(CLOCK_D / wide), CLOCK_BAND[0]), CLOCK_BAND[1])
        rng = self.rng
        self._ramp(p["warmth"], K["LUT_GAMMA"])
        pulse = _clamp01(p["pulse"])
        self.puff += (pulse - self.puff) * (1.0 - math.exp(-dt / 0.12)) if dt > 0 else 0.0
        t = self.t
        # how hard it burns for the fuel it has; that it builds and settles is now the fuel's doing
        vig = (0.45 + 0.75 * size) * (0.55 + 0.75 * e)
        self.vig_rel = vig / (0.825 * (0.55 + 0.75 * 0.5))      # (against the default Fire size and energy)
        self.size_rel = (0.45 + 0.75 * size) / 0.825      # (against the default Fire size: the governor's floor)
        bs = max(float(p["burn_speed"]), 0.0)
        # (a log being brought in takes seconds of frames: at a burn speed of 60 those were minutes of fuel, the
        # fire dwindling with its new log still in the hand.  While one is on its way the wood burns in real time.)
        if bs > 1.0 and any(getattr(self, "pending", ())):
            bs = 1.0
        dtf = dtr * bs                                  # (the wood burns in real time)
        P[I["FDT"]] = dtf
        P[I["FRT"]] = dts
        # (a narrow fire's thin flames feed its wood less: see F_KBETA; the brick hearth as laid is 1)
        fe = (1.0 - math.exp(-K["F_KBETA"] * self.breadth)) / (1.0 - math.exp(-K["F_KBETA"] * K["F_DREF"])) \
            if K["F_KBETA"] > 0.0 else 1.0
        gov = getattr(self, "gov", None) or 1.0           # (the governor: _fuel_tick)
        P[I["FK0"]] = K["F_K0"] / 60000.0 * fe * gov
        P[I["FKC"]] = K["F_KC"] / 60000.0
        P[I["FCR"]] = K["F_CR"]
        P[I["FCMIN"]] = K["F_CMIN"]
        P[I["FKAP"]] = K["F_KAPPA"]
        P[I["FBDRY"]] = K["F_BDRY"]
        P[I["FKW"]] = K["F_KW"]
        P[I["FHOX"]] = K["F_HOX"]
        P[I["FKE"]] = K["F_KE"]
        P[I["FKX"]] = K["F_KX"]
        P[I["FKR"]] = K["F_KR"]
        P[I["FCOND"]] = K["F_COND"]
        P[I["FVIG"]] = vig * K["F_GAS"] * GAS_NL * fe * (getattr(self, "draw", None) or 1.0) * self.fp.get("gas", 1.0)     # (fp gas: a place's own share)
        P[I["FEMB"]] = self.emb_level
        P[I["FDROPJ"]] = self.drop_j
        P[I["FCOG"]] = K["F_COG"] * fe                    # (the char's gas with the wood's: see F_KBETA)
        P[I["FSHED"]] = K["F_SHED"]
        P[I["FKCB"]] = K["F_KCB"]
        P[I["FUNDER"]] = K["F_UNDER"]
        P[I["FBEDR"]] = K["F_BEDR"] * math.sqrt(self.fp["foot"][0] * self.fp["foot"][1])     # (the bed this fire has)
        P[I["FBEDG"]] = K["F_BEDGAS"]
        P[I["FGRATE"]] = self.fp.get("under_air", 0.0)
        dr = float(p["draught"]) * self.fp["draught"][0] + self.fp["draught"][1]     # (the fireplace's air)
        # Out of doors, the wind (the fireplace's "wind", m/s at the box's top, at the default draught; the
        # draught setting scales it, 0 calm to 3.6 m/s at full): the far field the air relaxes to (lf_vel), with
        # gusts (WIND_OU).  It takes the place of the swaying sines, which were a draught in a room.
        wind = float(self.fp["wind"])
        if wind > 0.0:
            U = wind * math.sqrt(max(float(p["draught"]), 0.0) / 0.15)
            if dtr > 0:
                for j, (tau, sh) in enumerate(WIND_OU):
                    a_ = math.exp(-dtr / tau)
                    self.wou[j] = a_ * self.wou[j] + WIND_GUST * math.sqrt(sh * (1.0 - a_ * a_)) * float(self.wrng.standard_normal())
            if dtr > 0:
                self.wdir = (self.wdir + WIND_VEER * math.sqrt(dtr) * float(self.wrng.standard_normal())) % (2.0 * math.pi)
            P[I["WIND"]] = U * math.cos(self.wdir) * max(1.0 + sum(self.wou), 0.05) / CELL
            # (the swirls ride it at its mean over the box's height; wrapped every 16384 of the swirls' cells)
            self.windx = (self.windx + 0.75 * P[I["WIND"]] * dts) % (22.0 * 16384.0)
            P[I["WINDX"]] = self.windx
            self.wind_now = U * abs(math.cos(self.wdir))
        else:
            P[I["WIND"]] = P[I["WINDX"]] = 0.0
            self.wind_now = 0.0
        for l in range(NL):
            zs = (ZL[l] - ZL[0]) / 0.14                     # sheets 14 cm apart are as far out of step as before
            g = (math.sin(t * 0.37 + 1.9 * zs) + 0.7 * math.sin(t * 0.93 + 0.7 * zs + 2.0)
                 + 0.5 * math.sin(t * 2.31 + 3.1 * zs)) / 2.2
            P[I["GUST0"] + l] = dr * (0.9 / CELL) * (g + 0.5 * math.sin(t * 0.11)) if wind <= 0.0 else 0.0
        P[I["TIME"]] = t % 4096.0
        P[I["BUOY"]] = K["BUOY"] / CELL * (1.0 + 0.25 * self.puff)
        P[I["TURB"]] = K["TURB1"] * (0.5 + 1.2 * dr) * (0.7 + 0.6 * e) / CELL
        P[I["TURBK"]] = 1.0 / 22.0
        P[I["EPS0"]] = K["EPS0"]
        P[I["EPS1"]] = K["EPS1"]
        P[I["VISC"]] = K["VISC"]
        P[I["MACK"]] = K["MACK"]
        P[I["KAPPA"]] = K["KAPPA"]
        P[I["FUEL"]] = K["FUEL"]
        P[I["VOL"]] = K["VOL"]                           # (the fuel's sources carry vig themselves)
        P[I["PUFF"]] = 40.0 * self.puff
        P[I["THR"]] = 0.66 - 0.36 * min(vig, 1.3)
        P[I["SOOTF"]] = K["SOOTF"]
        P[I["SOOTO"]] = K["SOOTO"]
        P[I["C4"]] = K["C4"]
        P[I["CS"]] = K["CS"]
        P[I["C1"]] = K["C1"]
        P[I["O3"]] = K["O3"]
        P[I["XZ"]] = K["XZ"] if NL > 1 else 0.0
        P[I["XDEPTH"]] = K["XDEPTH"] / (ZL[1] - ZL[0]) if NL > 1 else 0.0     # (in this fire's sheets)
        # (sheets further apart, as a bigger fire's are, trade their gas that much more slowly: an eddy's exchange
        # goes as its speed over the distance)
        P[I["XDZ"]] = 1.0 / self.fp["scale"] if K["XDEPTH"] > 0.0 else 1.0
        P[I["XDK"]] = 1.0 - math.exp(-dt / 0.3)
        P[I["PLUME"]] = K["PLUME"] * K["O3"] * (1.0 - K["XZ"])      # (the rate the sheets' heat goes to room air)
        P[I["PLUMEK"]] = K["PLUME_THIN"]
        P[I["RK2"]] = K["RK2"]
        P[I["PATH"]] = K["PATH"]
        P[I["SPONGE"]] = K["SPONGE"]
        P[I["HOURG"]] = K["HOURGLASS"]
        P[I["TURB2"]] = K["TURB2"] * (0.6 + 0.8 * e)
        P[I["TURB2R"]] = K["TURB2_HZ"]
        P[I["TURB2T"]] = K["TURB2_TOP"]
        P[I["TURB2D"]] = K["TURB2_D"] / (DOM_W / GW)
        # (the puffing's wave by the length of this fireplace's flames against the hearth's: its governor's floor)
        fl = GOV_FLOOR.get(self.fp.get("name"), GOV_FLOOR["hearth"]) / GOV_FLOOR["hearth"]
        fpu = K["PULSE_HZ"] / math.sqrt(fl)
        self.pul_ph = (getattr(self, "pul_ph", 0.0) + fpu * dts) % 1.0
        P[I["PULA"]] = K["PULSE"]
        P[I["PULPH"]] = self.pul_ph
        P[I["PULK"]] = 2.0 * math.pi * fpu / (K["PULSE_U"] * math.sqrt(fl) / (DOM_W / GW))      # (DOM_W is this fireplace's own box: already x its scale)
        P[I["SEED"]] = float(self.seed % 9973)

        # crack jets: gas hissing from a split for a few seconds
        if dtr > 0:
            self.next_jet -= dtr
            if self.next_jet <= 0.0 and len(self.jets) < MAXJ and self.jet_cand:
                # from a patch of wood giving off gas hard under its char (the fuel's choice, one a log)
                sc_ = np.array([c[0] for c in self.jet_cand])
                _s, l, wx, wy, nx, ny = self.jet_cand[int(rng.choice(len(sc_), p=sc_ / sc_.sum()))]
                x, y, ny = (wx - X0) / DOM_W * GW, (1.0 - wy / DOM_H) * GH, -ny
                a = math.atan2(ny, nx) + rng.uniform(-0.5, 0.5)
                self.jets.append({"l": l, "x": x + 2.0 * nx, "y": y + 2.0 * ny, "dx": math.cos(a), "dy": math.sin(a),
                                  "age": 0.0, "life": float(rng.uniform(1.5, 9.0)), "k": float(rng.uniform(0.5, 1.0)),
                                  "f": float(rng.uniform(5.0, 11.0)), "ph": float(rng.uniform(0, 6.28))})
                self.next_jet = float(rng.exponential(7.0 / (0.4 + 1.2 * vig)))
        live = []
        for n, jt in enumerate(self.jets):
            jt["age"] += dtr
            if jt["age"] >= jt["life"]:
                continue
            live.append(jt)
        self.jets = live
        P[I["NJ"]] = len(live)
        for n, jt in enumerate(live):
            a = jt["age"]
            env = min(a / 0.25, 1.0) * min((jt["life"] - a) / 0.6, 1.0)
            env *= 0.7 + 0.3 * math.sin(a * jt["f"] + jt["ph"])
            k = jt["k"] * env
            acc = (0.9 / CELL) * k / 0.05                       # reaches ~0.9 m/s within 50 ms
            P[P_JET + 8 * n: P_JET + 8 * n + 8] = (jt["l"], jt["x"], jt["y"], 1.0 / (4.5 * 4.5), jt["dx"] * acc,
                                                    jt["dy"] * acc, 120.0 * k, 0.5)

        # pops: a few sparks thrown out, and single ones drifting up
        for c in range(4):
            P[P_SPAWN + 8 * c + 4] = 0.0
        if dtr > 0 and draw:
            ck = float(p["crackle"]) * (0.5 + 1.0 * e) * (0.6 + 0.8 * vig)
            self.next_pop -= dtr
            c = 0
            while self.next_pop <= 0.0 and c < 4:
                l, x, y, nx, ny = self.cracks[int(rng.integers(len(self.cracks)))]
                big = rng.uniform() < 0.22
                cnt = int(rng.integers(4, 14)) if big else 1
                P[P_SPAWN + 8 * c: P_SPAWN + 8 * c + 8] = (
                    l, x, y, self.spk_ptr, cnt, (420.0 if big else 120.0), (500.0 if big else 250.0),
                    float(rng.integers(1, 1 << 20)))
                self.spk_ptr = (self.spk_ptr + cnt) % NSPK
                self.next_pop += float(rng.exponential(1.0 / max(2.6 * ck, 1e-3))) if ck > 1e-3 else 1e9
                c += 1
            if ck <= 1e-3:
                self.next_pop = 0.5
        P[I["DT"]] = dts
        P[I["FRAME"]] = self.frame % 65536
        if dts <= 0.0:
            self.P.set(P)
            return
        self.t += dts
        self.frame += 1
        # physics steps a second (two a frame at 60 by default; up to eight a frame)
        held = bool(getattr(self, "_held_now", False))
        dtn = dtr * FLOW_SPEED                           # (the steps' count: at the clock the look was approved at)
        hz = self._fit_hz(round(K["SUB_HZ"] / 30.0) * 30.0, held, dt, dtn / dt if dt > 0.0 else FLOW_SPEED)
        nsub = min(2 * MAX_SUB, max(1, int(math.ceil(dtn * hz - 1e-6))))
        # ... of the stream's own frame.  When the renderer holds this scene to every second or third frame because
        # it ran late, a render covers two or three frames' time: taking two or three times the steps made each
        # render cost that much more, so it measured as too dear for ever and never came back to every frame
        # (seen 21 Dec: 30 fps for good after one busy second).  A held render takes one frame's steps, longer.
        if held:
            nsub = min(nsub, max(1, int(math.ceil(self.dt_frame * (dtn / dt) * hz - 1e-6))))
        if getattr(self, "fr_now", None) is not None:
            self.fr_now[3] = nsub
        hs = min(dts / nsub, 1.0 / 50.0)
        P[I["H"]] = hs
        nref = max(hs * STEP_REF_HZ, 1.0) if STEP_REF_HZ > 0.0 else 1.0
        P[I["NREF"]] = nref
        self.nref = nref
        if nref > 1.01:                                  # (the hourglass filter's share is by the step)
            P[I["HOURG"]] = 1.0 - (1.0 - K["HOURGLASS"]) ** nref
        P[I["VDAMP"]] = math.exp(-K["VDAMP"] * hs)
        P[I["XV"]] = 1.0 - math.exp(-K["XV"] * hs) if NL > 1 else 0.0
        P[I["VCOLD"]] = K["VCOLD"]
        P[I["WDRAG"]] = K["WDRAG"]
        P[I["FING"]] = K["FINGERS"]
        P[I["VENT"]] = K["VENT"]
        P[I["VENTX"]] = 1.0 / K["VENT_M"]
        P[I["FINGX"]] = 1.0 / K["FINGER_M"]
        P[I["FINGU"]] = K["FINGER_UP"]
        P[I["WDRAGR"]] = (DOM_W / GW) / K["WDRAG_M"]
        P[I["SOLID"]] = math.exp(-25.0 * hs)
        P[I["KB"]] = 1.0 - math.exp(-KR * hs)
        P[I["DIFF"]] = K["DIFF"] * 2.0e-5 * hs / (DOM_W / GW) ** 2
        # Smoke is what did not burn (owner, 21 Dec: "when flames die down on an area of wood, _that's_ when smoke
        # comes out. particulate smoke is a function of incomplete combustion; more complete (bigger flame) = less
        # smoke").  So its source is local and physical: wood gas that leaves a spot with no flame over it and
        # cools unburnt.  A good flame burns its gas and nearly all its soot, and gives next to none; the setting
        # is how smoky the fuel is (0.25: ordinary dry logs).  Wood that is hot but not alight gives off its own
        # (the fuel model's map, read at surf_smoke).  A bonfire's pile smoulders more of its wood than a grate
        # does: the fireplace's "smoky" raises the pale kind (tar), never the soot.
        amt = (max(K["SMOKE"], 0.0) / 0.25) ** 1.5
        smoky = self.fp["smoky"]
        # A smoky place's smoke is the flames' own: soot that escapes a tongue's tip as it tears off and cools (owner,
        # 22 Dec: "it's PARTICULATE smoke that comes FROM the flame, not from the firebase").  What the wood gives off
        # where nothing over it burns stays at the hearths' level wherever the fire is.
        P[I["SMKSOOT"]] = K["SMOKE_SOOT"] * amt * 0.015 * smoky ** 3.0     # (the bonfire, 7: x340)
        P[I["SMKFUEL"]] = K["SMOKE_FUEL"] * amt
        P[I["SMKSURF"]] = K["SMOKE_SURF"] * amt * 0.45        # (0.3 until 22 Dec: "more smoke in general")
        P[I["SMKT"]] = K["SMOKE_T"]
        P[I["SMKTHIN"]] = K["SMOKE_THIN"] * self.fp["thin"]      # (a place's own "smoke_thin" is at the setting's default)
        P[I["SMKCOOLX"]] = K["SMOKE_COOLX"]
        # (the side the wind blows out of still takes the smoke off; the side it blows to lets it go as it is
        # carried, once the wind is enough to carry it)
        P[I["SMKSIDER"]] = 1.0          # (the wind swings: smoke fades at both sides of the box)
        P[I["SMKSPREAD"]] = min(K["SMOKE_SPREAD"] * self.fp.get("smoke_spread", 1.0) * nsub * (nref if nref > 1.01 else 1.0) * 120.0 / K["SUB_HZ"], 1.0)   # (set per 120 Hz step)
        P[I["HSM"]] = hs * nsub
        P[I["SMKFLUE"]] = K["SMOKE_FLUE"] / CELL
        self.P.set(P)

        k, Pg = self.k, self.P
        # the fuel's step, the bed's, and where the gas comes from this frame
        self.fuel_t += dtf
        self._ls_push()
        launch_2d(k["lf_fuel"], NU, NV * MAX_LOGS, (self.fA, self.fA1, self.fB, self.fC, self.logs, self.lx, self.s[0],
                                                     self.va, self.phi, self.bed, Pg, self.fD, self.bin, self.ls))
        self.fA, self.fA1 = self.fA1, self.fA
        launch_2d(k["lf_bed"], BW, BD, (self.bed, self.bed1, self.logs, self.fA, self.fB, self.phi, Pg, self.bin))
        self.bed, self.bed1 = self.bed1, self.bed
        launch_2d(k["lf_bark"], GW // 2, GH // 2 * NL, (Pg, self.logs))
        launch_2d(k["lf_src"], GW, GH * NL, (self.geo, self.gsm, self.logs, self.fA, self.fB, self.fC, self.bed, Pg))
        self.drop_j = -1
        if self.frame % 30 == 0:
            self._publish()
        if self.pile.awake:                              # something in the pile is moving (else this costs nothing)
            self.pile.step(dt)
            self.tgt = self.pile.poses()
        if self.crumble:
            self._crumble(dt)
        live = self._live_trace()                        # what is moving is drawn where it is, every frame
        if self.fs_ev is not None:                       # (one of the fuel's slower jobs a frame, never two)
            self.fs_ev.synchronize()                     # (there already, unless the GPU is a whole frame behind)
            self.fs_ev = None
            self.bed_h = self.bed_pin.copy()
            self._fuel_tick(K, self.add_req)
        elif not (live and self.live_fast):              # (while logs creep the whole trace goes on: 22 Dec)
            self._retrace_step(dt)
        if self.frame % 32 == 0:
            # What the logs are doing, for the fuel's slow decisions: summed on the GPU and copied out behind this
            # frame's work, and read at the next frame (always the next: the same fire every run).  Read here,
            # it held the frame up until the GPU had done everything queued before it.
            k["lf_fsum"]((1,), (MAX_LOGS + 1,), (self.fA, self.fB, self.logs, self.bed, self.fsum, Pg, self.fD, self.lx,
                                                 self.fsum2, self.bin, np.int32(1 if self.shape_mark else 0)))
            self.shape_mark = False
            self.fsum2.get(out=self.fs2_pin, blocking=False)
            self.fsum.get(out=self.fs_pin, blocking=False)
            self.fA.get(out=self.fa_pin, blocking=False)
            self.bed.get(out=self.bed_pin, blocking=False)
            self.fs_ev = self.ctx.cp.cuda.Event()
            self.fs_ev.record()
        k["lf_depth"]((1, 1, 1), (DMW, DMH, 1), (self.s[0], self.dmap, Pg))
        launch_2d(k["lf_rturb"], VW, VH * NL, (self.rturb, Pg))
        for _ in range(nsub):
            sa, sb, so = self.s
            launch_2d(k["lf_vel"], VW, VH * NL, (self.va, self.vb, sa, self.geo, Pg, self.pw[0], self.rturb))
            launch_2d(k["lf_conf_r" if self.nref > 1.01 else "lf_conf"], VW, VH * NL, (self.vb, self.va, sa, Pg))
            launch_2d(k["lf_div"], VW, VH * NL, (self.va, self.dv, sa, self.q, Pg))
            k["lf_coarse"]((NL, 1, 1), (VW // 8, VH // 8, 1), (self.pa, self.dv, self.pc))
            for j in range(JACOBI // JK * (STEP_REF_PASSES if self.nref > 1.01 else 1)):
                k["lf_jacobik"]((VW // 16, VH * NL // 16, 1), (16, 16, 1),
                                (self.pa, self.pb, self.dv, self.pc, np.int32(j == 0)))
                self.pa, self.pb = self.pb, self.pa
            launch_2d(k["lf_proj"], VW, VH * NL, (self.va, self.vb, self.pa))
            self.va, self.vb = self.vb, self.va
            launch_2d(k["lf_sca"], GW, GH * NL, (sa, sb, self.va, Pg))
            launch_2d(k["lf_scb_r" if self.nref > 1.01 else "lf_scb"], GW, GH * NL, (sa, sb, so, self.q, self.va, self.geo, Pg, self.gsm))
            self.s = [so, sb, sa]
        # smoke is slow and soft: carried once a frame over the frame's whole time, not at every physics step
        launch_2d(k["lf_smoke"], VW, VH * NL, (self.m[0], self.m[1], self.s[0], self.va, self.geo, Pg, self.gsm,
                                               self.pw[0], self.pw[1]))
        self.pw.reverse()
        self.m.reverse()

    # ------------------------------------------------------------------ render
    def render(self, t_local: float, dt: float, out) -> None:
        # The stream's frame, and whether this scene is held to every second frame, from the renderer's own rate
        # (ctx.fps: the stream's, divided while it holds).  It was the shortest gap ever seen between renders: one
        # early render made every normal frame look late, and the physics dropped to 60 steps for good (owner, 22
        # Dec: "we had better flicking performance this morning").
        fz = float(getattr(self.ctx, "fps", 0) or 0) / self.hdr_every
        if fz > 0.0:
            self._fps_full = max(getattr(self, "_fps_full", 0.0), fz)
            self.dt_frame = 1.0 / self._fps_full
            self._held_now = fz < 0.75 * self._fps_full
        self._frame_times(False)
        if getattr(self, "long_frames", 0) > 0:          # (a long frame said, and the dear renders after it while
            self.long_frames -= 1                        # the picture is traced: so many renders, then unsaid)
            if self.long_frames == 0:
                self.long_frame_ms = 0.0
        p = self.step_params(dt)
        # Another fireplace is another fire, laid afresh: the picture goes to black first, the new fire is laid in
        # the dark, and it comes up (owner, 21 Dec: "manage transitions more smoothly (e.g. fade to black, fade
        # from black)").
        fdt = min(max(dt, 0.0), 0.05)
        tgt = self.easer.target
        if p.get("style", self.fp["name"]) == self.fp["name"] and self.fade >= 1.0 and self.frame - getattr(self, "_review_at", -99) > 12 \
                and (abs(float(tgt.get("zoom", 1.0) or 1.0) - self.zoom) > 0.004
                     or abs(float(tgt.get("vshift", 0.0) or 0.0) - self.vshift) > 0.004):
            self._review(float(tgt.get("zoom", 1.0) or 1.0), float(tgt.get("vshift", 0.0) or 0.0))
        if p.get("style", self.fp["name"]) != self.fp["name"]:
            self.fade = max(self.fade - fdt / FADE_OUT_S, 0.0)
            if self.fade <= 0.0:
                # (laid inside this one frame, in the dark: seconds on a slow card.  The renderer's guard takes a
                # frame of 3 s for a hang unless it was said ahead: guard.py, long_frame_ms)
                add = self.add_req                       # (pressed while the picture was going dark: the new fire's)
                self.long_frame_ms, self.long_frames = 15000.0, 240
                self.setup(self.ctx, dict(self.easer.target))
                self.long_frame_ms, self.long_frames = 15000.0, 240
                self.add_req = add
                p = self.step_params(0.0)
        elif self.fade < 1.0:
            self.fade = min(self.fade + fdt / FADE_IN_S, 1.0)
        P, I = self.Ph, P_IDX
        K = self._knobs(p)
        e = _clamp01(p["energy"])
        P[I["GAIN"]] = K["GAIN"]
        P[I["HOLLOW"]] = K["HOLLOW"]
        P[I["HSOFT"]] = K["HSOFT"]
        P[I["THOT"]] = K["T_HOT"]
        P[I["TTIP"]] = K["T_TIP"]
        P[I["YF"]] = K["Y_F"]
        P[I["YSHAPE"]] = K["Y_SHAPE"]
        P[I["SOOTK"]] = K["SOOT_K"]
        P[I["EMBX"]] = (0.62 - K["LUT_GAMMA"]) / max(K["LUT_GAMMA"], 0.05)
        P[I["SHP"]] = K["SHOULDER_P"]
        P[I["INSET"]] = K["INSET"]
        P[I["EDGEK"]] = K["EDGE_K"]
        P[I["DEPTH"]] = K["DEPTH"]
        P[I["SHEET"]] = K["SHEET"]
        P[I["CONTR"]] = K["CONTRAST"]
        P[I["RIM"]] = K["RIM"]
        P[I["STREAK"]] = K["STREAK"]
        P[I["BLUE"]] = K["BLUE"]
        P[I["BLUEV"]] = K["BLUE_V"]
        P[I["EXPO"]] = float(p["exposure"]) * (1.0 + 0.12 * self.puff)
        P[I["BLOOM"]] = 0.16 * float(p["bloom"])
        P[I["HAZE"]] = 0.004 * float(p["haze"])
        P[I["LIGHT"]] = 1.1 * float(p["surround"])
        P[I["AMB"]] = 0.0015 * float(p["surround"]) * self.fp["light"]
        P[I["HTOE"]] = 0.0 if self.fp["kind"] else HEARTH_TOE * float(p["surround"]) / 0.6
        P[I["EMBG"]] = 30.0 * float(p["embers"])
        P[I["EMBT"]] = 0.58 + 0.05 * e
        P[I["EMBL"]] = 0.55 * float(p["surround"])
        P[I["SPKG"]] = 22.0
        P[I["SPKR"]] = K["SPARK_RATE"] * float(p["crackle"]) / 0.4
        P[I["EDGE"]] = 0.06
        P[I["SHUT"]] = K["SHUTTER"] * min(max(0.5 * dt, 1.0 / 120.0), 1.0 / 100.0) if dt > 0 else 0.0
        fd = self.fade * self.fade * (3.0 - 2.0 * self.fade)
        P[I["GAINOUT"]] = min(max(float(p["intensity"]), 0.0), 2.0) * fd * fd      # (squared: the gain is of light)
        P[I["SMKLIT"]] = 0.9 * K["SMOKE_LIT"] * self.fp.get("smoke_lit", 1.0)
        P[I["SMKTAU"]] = K["SMOKE_TAU"]
        P[I["SMKAMB"]] = K["SMOKE_AMB"] * float(p["surround"])
        P[I["SMKVH"]] = 2.0 * self.cam[1] * self.fp["cam"][2]                # metres of height the screen shows at the fire
        P[I["SMKLR"]] = np.float32(1.0) / np.float32(0.14 * self.fp["scale"]) ** 2     # (the firelight's reach on smoke: 0.14 m x the fire's size)
        P[I["LNORM"]] = (SCENE_LIGHT_K * SCENE_LIGHT_STYLE.get(self.fp["name"], 1.0)
                         * P[I["SMKVH"]] ** 2 * self.w / self.h)             # the fire's light for the flames' mean over the screen
        P[I["LEASE"]] = 1.0 - math.exp(-dt / LIGHT_EASE_S) if dt > 0 else 1.0
        self._advance(p, dt)
        k, w, h = self.k, self.w, self.h
        self.ez.reverse()
        self.xz.reverse()
        launch_2d(k["lf_emit"], EW, EH * NL, (self.s[0], self.q, self.E0, self.lut, self.P, self.va, self.geo, self.elit,
                                              self.ez[1], self.ez[0], self.hacc))
        self.ctx.cp.sum(self.hacc, axis=0, out=self.hsum)
        # (how far the shutter can bring light: the gas's top speed, the time the eye sums, a texel for the bilinear,
        # one over; in blocks of 32 x 8)
        reach = 1.01 * 0.5 * 4.0 * (VMAX / self.fp["scale"]) * float(self.Ph[P_IDX["SHUT"]]) + 3.0
        launch_2d(k["lf_near"], EW // 32, NL * EH // 8, (self.ez[0], self.enear, np.int32(EW // 32), np.int32(NL * EH // 8),
                                                        np.int32(math.ceil(reach / 32.0)), np.int32(math.ceil(reach / 8.0))))
        launch_2d(k["lf_shut"], EW, EH * NL, (self.E0, self.E, self.va, self.P, self.elit, self.ez[0], self.xz[1], self.xz[0],
                                              self.enear))
        k["lf_sparks"](((NSPK + 63) // 64,), (64,), (self.sp, self.va, self.E, self.lut, self.P, np.int32(NSPK),
                                                         self.s[0], self.geo, self.elit, self.xz[0]))
        launch_2d(k["lf_dil"], EW // 32, NL * EH // 8, (self.elit, self.edil, np.int32(EW // 32), np.int32(NL * EH // 8), np.int32(0)))
        launch_2d(k["lf_dil"], EW // 32, NL * EH // 8, (self.xz[0], self.zdil, np.int32(EW // 32), np.int32(NL * EH // 8), np.int32(1)))
        sz = self.mip_sz
        clip = int(self.fp.get("closed", False))
        if clip:
            self.osum.fill(0.0)
        launch_2d(k["lf_pre"], sz[0], sz[1], (self.E, self.mip[0], np.int32(sz[0]), np.int32(sz[1]), self.g2,
                                             np.int32(w), np.int32(h), self.P, self.zdil, self.osum, np.int32(clip)))
        i32, m, zero, one = np.int32, self.mip, np.float32(0.0), np.float32(1.0)
        launch_2d(k["lf_blur"], sz[2], sz[3], (m[0], i32(sz[0]), i32(sz[1]), m[1], i32(sz[2]), i32(sz[3]), zero))
        launch_2d(k["lf_blur"], sz[4], sz[5], (m[1], i32(sz[2]), i32(sz[3]), m[2], i32(sz[4]), i32(sz[5]), zero))
        k["lf_chain"]((1, 1, 1), (32, 32, 1), (*self.mip, self.sz, self.phi, self.P, self.hsum, self.osum))
        launch_2d(k["lf_blur"], sz[4], sz[5], (m[3], i32(sz[6]), i32(sz[7]), m[2], i32(sz[4]), i32(sz[5]), one))
        launch_2d(k["lf_blur"], sz[2], sz[3], (m[2], i32(sz[4]), i32(sz[5]), m[1], i32(sz[2]), i32(sz[3]), one))
        # live shadows: the sources where the flames are now; the cells' spots and what can shadow them, again after
        # a trace (not more than 15 times a second); and every frame the shadows (lf_comp and lf_meter read them)
        if SHADOW_LIVE > 0:
            self.lv_f += 1
            first = self.lv_at < 0
            k["lf_lvs"]((1,), (16,), (self.phi, self.logs, np.int32(self.nslot), self.camp,
                                      np.int32(self.mip_sz[4]), np.int32(self.mip_sz[5]), np.float32(SHADOW_LIVE_DZ)))
            turns, cells = (1 if first else max(int(SHADOW_LIVE_TURNS), 1)), False
            # (the cells again: after a trace, and every so often, as the windows' box follows the flames)
            if self.lv_f - self.lv_at >= (4 if self.lv_dirty else SHADOW_LIVE_REDO):
                launch_2d(k["lf_lv0"], self.lv_ws, self.lv_hs, (self.g2, self.g3, self.logs, np.int32(self.nslot), self.camp,
                                                                self.lv_s0, self.lv_mk, np.int32(w), np.int32(h), self.lv_box,
                                                                self.phi, np.int32(self.mip_sz[4]), np.int32(self.mip_sz[5]),
                                                                self.g1, self.g5, self.g6, np.int32(0), self.lv_ld, self.lv_li))
                self.lv_dirty, self.lv_at, cells = False, self.lv_f, True
            if self.gi_n < GI_RAYS and (self.gi_n == 0 or not cells):
                self._gi_step()
            k["lf_gi2"]((-(-self.lv_n // 256),), (256,), (self.gi_T, self.phi, self.gi_o, np.int32(self.lv_n)))
            # (in turns: a part of the cells a frame, and a frame that has found the cells again leaves the shadows to the next)
            if turns == 1 or not cells:
                self.lv_ph = (self.lv_ph + 1) % turns
                launch_2d(k["lf_lv1"], self.lv_ws, -(-self.lv_hs // turns),
                          (self.lv_s0, self.lv_mk, self.lv_li, self.lv_ld, self.logs, self.camp, self.phi, np.int32(w),
                           np.int32(h), np.int32(turns), np.int32(self.lv_ph), np.float32(SHADOW_LIVE_SKIP), self.gi_o))
        k["lf_meter"]((1, 1, 1), (32, 32, 1), (self.g0, self.g1, self.g3, self.phi, self.P, self.lut, np.int32(w), np.int32(h),
                                               self.g5))
        launch_2d(k["lf_smup"], GW, GH * NL, (self.m[0], self.mu, self.smk))
        launch_2d(k["lf_dil"], GW // 32, NL * GH // 8, (self.smk, self.smd, np.int32(GW // 32), np.int32(NL * GH // 8), np.int32(0)))
        k["lf_el"]((1,), (1,), (self.lut, self.P, self.phi))
        launch_2d(k["lf_comp"], w, h, (self.g0, self.g1, self.g2, self.E, self.mip[0], self.mip[1], self.phi, self.lut,
                                      self.buf, np.int32(w), np.int32(h), np.int32(sz[0]), np.int32(sz[1]),
                                      np.int32(sz[2]), np.int32(sz[3]), self.P, self.mu, self.g3, self.g4,
                                      self.fA, self.fB, self.bed, self.edil, self.smd, self.g5,
                                      self.gi_o, self.g6, self.camp, self._more(w, h), np.float32(PEAK_X)))
        W, H = self.ctx.width, self.ctx.height
        if self.det is not None and self.det_k > 0.0:    # (what is built, at the output's own pixels: the detail layer)
            kd = np.float32(self.det_k * self.det_k * (3.0 - 2.0 * self.det_k))
            if (W, H) == (2 * w, 2 * h):
                launch_2d(k["lf_fin2"], w, h, (self.buf, out, np.int32(w), np.int32(h), self.det, self.det_lut, kd))
            else:
                launch_2d(k["lf_fin"], W, H, (self.buf, out, np.int32(w), np.int32(h), np.int32(W), np.int32(H),
                                             self.det, self.det_lut, kd))
        elif (W, H) == (2 * w, 2 * h):
            launch_2d(k["lf_up2"], w, h, (self.buf, out, np.int32(w), np.int32(h)))
        else:
            present(self.ctx, self.buf, out)
            if self.mirror:
                out[...] = out[:, ::-1].copy()
        if self.hdr_on:
            self.hdr_drawn(out, self.more[:, ::-1].copy() if self.mirror else self.more, w, h, dt)
        self._detail_step(dt)
        self._frame_times(True)

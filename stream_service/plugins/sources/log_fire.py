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

import logging
import math
import zlib

import numpy as np

from stream_service.gpu import raw_module
from stream_service.plugins.base import Source

from stream_service.plugins._lib.cuda import HELPERS, launch_2d
from stream_service.plugins._lib.logpile import make_pile, where_to_lay
from stream_service.plugins._lib.params import num, standard_scene_params
from stream_service.plugins._lib.upsample import internal_size, present
from stream_service.plugins._lib.params import flag as _flag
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
CRUMBLE_S = 1.6                # seconds a spent piece takes to sink into the bed
JACOBI = 28
JK = 4                         # ... taken this many to a launch (lf_jacobik)
assert VW % 16 == 0 and VH % 16 == 0 and JACOBI % JK == 0
SUB_HZ = 120.0
MAX_SUB = 4
LUT_N = 256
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
TUNE = {"BUOY": 20.0,      # lift of gas at temperature 1, m / s^2 (gas at 1500 K in room air: ~4 g; a slice
                           # entrains less than a round plume would, so about half that: the gas peaks near 3.5 m/s,
                           # as a fire this size does)
        "EPS0": 2.5, "EPS1": 1.0, "VISC": 16.0, "MACK": 0.6, "KAPPA": 0.45, "FUEL": 125.0, "VOL": 13.0,
        "SOOTF": 26.0, "SOOTO": 80.0, "C4": 4.5, "CS": 1.2, "C1": 0.9, "O3": 3.5, "VDAMP": 0.6, "VCOLD": 2.5,
        "SPONGE": 8.0,      # the open faces soak up sloshing; the air round the fire is left free to be drawn in
        "RK2": 1.0,         # gas is traced back through the mid-point of its path (a straight trace smears swirls)
        "PATH": 1.0,        # fuel is met along the gas's path this step, not only where it lands
        "DIFF": 1.0,        # x the real diffusivity of hot gas (2e-5 m2/s at room temperature, ~T^1.5)
        "TURB1": 0.5,       # the slow drifting swirls put in from outside
        "TURB2": 1.9,       # the small quick eddies a flat slice can't make itself (share of the gas's own speed)
        "TURB2_HZ": 26.0,   # ... and how fast they turn over
        "TURB2_TOP": 0.8,   # ... and how much stronger they are by three times that distance (the tips flick)
        "TURB2_D": 0.08,    # ... and how far above the wood they reach full strength, m (0: everywhere)
        # Physics steps a second (snapped to a whole number per 60 fps frame).  240: at 120 a fast tip crosses the
        # smallest eddies in under a step, and what the step cannot follow shows as scallops (ladder 6.5 at 120,
        # 5.3 at 180, 4.5 at 240, measured 21 Dec with the smear cut to a quarter).
        "SUB_HZ": 240.0,
        # The smear along the gas's motion, x half a frame (1/120 s at 60 fps).  It was 1.0, "the eye's
        # persistence": wrong at 60 fps, where the eye does its own on what the screen shows, and the tips (3-5 m/s)
        # came out 3-4 cm long and soft (owner, 21 Dec: "it feels a bit...motion blurred").  A little is kept so a
        # fast tip is a short streak and not two separate images.
        "SHUTTER": 0.25,
        "GAIN": 5.5,        # the soot's brightness
        "VENT": 0.8,        # how far the wood's gas comes from spots, not evenly along it (0..1)
        "VENT_M": 0.026,    # how big the spots are, m
        "XZ": 0.5,          # of the air a sheet takes from the third dimension, the share that is its neighbour
                            # sheets' gas (heat, fuel, soot and all) and not room air; an outer sheet's far side is room
        "XV": 2.0,          # how fast a sheet's slow movement is drawn to its neighbours' (per second)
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
    "SHEET": 0.35,          # the brightness of the burning sheet seen edge on, against the glow of the gas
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
         "flicker_speed": ("TURB2_HZ", 4.0, 40.0, "Flicker speed"),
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
    "SMOKE_LIT": 1.0,       # how strongly it catches the firelight
    "SMOKE_SOOT": 14.0,     # dark smoke per unit of soot that goes out (at SMOKE 0.25)
    "SMOKE_FUEL": 1.2,      # pale smoke per unit of wood gas that cooled unburnt, / s
    "SMOKE_SURF": 1.5,      # pale smoke off wood that is heating but not alight, / s (the fuel model's to drive)
    "SMOKE_SPREAD": 0.6,    # how much cooled smoke blurs each step (0: wisps stay sharp, 1: ~3e-4 m2/s)
    "SMOKE_FLUE": 0.3,      # the flue's draw on the air over the hearth, m/s upward (it carries cooled smoke off)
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
    "F_CR": 75.0,       # the char's insulation: exp(-CR x its thickness in m) ...
    "F_CMIN": 0.1,      # ... never below this
    "F_KAPPA": 0.6,     # char left per wood gone (the log shrinks by the rest)
    "F_BDRY": 0.06,     # how fast a dry surface takes up the heat of the gas on it, / s (a tenth of it when wet)
    "F_KW": 0.15,       # drying, / s per unit of heat
    "F_HOX": 0.16,      # heat from the char burning
    "F_KE": 0.30,       # heat an open surface radiates away
    "F_KX": 0.5,        # heat traded with a surface facing it
    "F_KR": 0.10,       # heat from the flames' glow
    "F_BEDR": 0.12,     # how far up the ember bed's glow heats a log's underside: the bed's half width, metres (0: touching only)
    "F_COND": 0.02,     # heat creeping along the surface
    "F_UNDER": 0.3,     # how much of the gas from a log's underside its slice gets
    "F_GAS": 0.5,       # gas in the slices per unit of wood going (sets the flames' size for a pile burning well)
    "F_COG": 0.25,      # gas off glowing char, the logs' and the bed's (it burns blue, with no soot)
    "F_SHED": 2.0e-4,   # char dropping to the bed, / s
    "F_KCB": 2.5e-4,    # the bed's char burning, / s
    "F_MOIST": 0.35,    # a new log's moisture
    "F_BREAK": 0.8,     # a log breaks in two where it has necked to this share of its thickness (and under 2.4 cm)
    "F_ADD_AT": 0.55,   # a new log goes on when the flames have died back to this share of a full fire's (0 = never)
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
    "TURB2R", "SHUT", "HOURG", "TURB2D")
_P_FUEL = ("FDT", "FRT", "FK0", "FKC", "FCR", "FCMIN", "FKAP", "FBDRY", "FKW", "FHOX", "FKE", "FKX", "FKR",
           "FCOND", "FVIG", "FEMB", "FDROPJ", "FCOG", "FSHED", "FKCB", "FUNDER", "FBEDR")        # the fuel model's
_P_SMOKE = ("SMKSOOT", "SMKFUEL", "SMKSURF", "SMKT", "SMKTHIN", "SMKSPREAD", "SMKLIT", "SMKTAU", "SMKAMB", "SMKVH", "SMKFLUE", "HSM")   # the smoke's
_P_LOOK = ("THOT", "TTIP", "YF", "YSHAPE", "SOOTK", "SHP", "INSET", "EDGEK", "SPKR", "DEPTH", "STREAK", "BLUEV", "WDRAG", "WDRAGR", "FING", "FINGX", "FINGU", "SHEET", "VENT", "VENTX", "CONTR", "RIM", "TURB2T", "EMBX")        # the colour's
P_IDX = {n: i for i, n in enumerate(_P_GAS + _P_FUEL + _P_SMOKE + _P_LOOK)}
# how the settings are grouped on the tuning page (static/scene-settings.html); the rest fall under "Scene"
# The page shows two short groups: what you could change about a real fire in a real room, and how it is looked at.
# Everything else is the model's calibration (constants that stand in for physics the three slices do not resolve);
# a group named "Calibration/..." is folded shut on the page.  A knob named nowhere lands in "Calibration/Other".
GROUPS = {"Fire": ("style", "fire_size", "draught", "smoke", "crackle", "embers", "burn_speed", "new_log_at", "add_log"),
          "Picture": ("exposure", "warmth", "bloom", "haze", "surround"),
          "Calibration/Flame motion": ("flicker", "flicker_speed", "smooth_foot", "tip_flicker", "lift", "still_air", "swirl",
                                       "thread_burn", "air_mixing", "vents", "vent_size", "fingers", "finger_gap",
                                       "sheltered", "persistence", "physics_hz"),
          "Calibration/Fuel": ("wood_gas", "gas_push", "flame_cooling", "soot_cooling", "wood_rate", "char_insulation",
                               "ember_heat", "wood_moisture"),
          "Calibration/Colour": ("core_temp", "tip_temp", "fresh_share", "gold_keep", "soot_opacity", "heart_contrast",
                                 "rim", "sheet_glow", "depth_shading", "streaks", "glow_contrast", "edge_falloff",
                                 "blue", "blue_speed", "flame_gain", "path_to_white", "highlight_tail"),
          "Calibration/Smoke": ("smoke_temp", "smoke_thin", "smoke_lit")}
P_JET = 160
P_SPAWN = P_JET + 8 * MAXJ
P_LEN = P_SPAWN + 8 * 4

_DEFS = "".join(f"#define {k} {v}\n" for k, v in {
    "NL": NL, "VW": VW, "VH": VH, "GW": GW, "GH": GH, "EW": EW, "EH": EH, "LUTN": LUT_N,
    "P_JET": P_JET, "P_SPAWN": P_SPAWN, "MAX_LOGS": MAX_LOGS, "JK": JK}.items())
_DEFS += "".join(f"#define P_{k} {v}\n" for k, v in P_IDX.items())
_DEFS += (f"#define DOMW {DOM_W}f\n#define DOMH {DOM_H}f\n#define DOMX0 {X0}f\n#define VMAXC {VMAX}f\n"
          f"#define T_INJ {T_INJ}f\n#define T_IGN {T_IGN}f\n#define S_ST {S_ST}f\n#define HEATK {HEAT}f\n"
          f"#define T_SHEET {T_SHEET}f\n#define LUTMAX {LUT_MAX}f\n#define ZWALL {ZW}f\n"
          f"#define ZL_INIT {{{', '.join(f'{z}f' for z in ZL)}}}\n#define SLW {3.0 / NL}f\n")
assert len(ZL) == NL and len(P_IDX) <= P_JET

NU, NV = 32, 16                # a log's fuel map: patches along it, and round it
BW, BD = 48, 32                # the ember bed's map on the hearth floor
BED = (-0.36, -0.24, 0.72, 0.48)   # ... which covers x0, z0, width, depth (metres)
_DEFS += (f"#define NU {NU}\n#define NV {NV}\n#define BW {BW}\n#define BD {BD}\n#define BEDX0 {BED[0]}f\n"
          f"#define BEDZ0 {BED[1]}f\n#define BEDW {BED[2]}f\n#define BEDD {BED[3]}f\n#define MAXCO {MAXCO}\n")

# The fireplace (style): the numbers the kernels draw the place from, after the camera's in CP (see FIREPLACES).
_FP = ("KIND", "HASBACK", "Z0", "W0", "Z1", "W1", "H1", "R1", "Z2", "W2", "H2", "R2", "FY", "BEDW", "BEDZ0", "BEDZ1",
       "FOOTX", "FOOTZ", "MBACK", "MCHA", "MCHB", "MPLATE", "MFRONT", "MFLOOR", "MHEARTH", "BAND1", "MWALL", "BOUNCE",
       "NBOX", "TINT", "TINT_G", "TINT_B", "SOOT", "SOOTR", "BAND2", "MSURR",
       "CARVED", "NIN", "NVL", "ZF", "GRIDP", "GRIDW", "GRIDT", "GLOWH", "GLOWS")
# where they start in CP; where the hearth's light back (FP_NVL x {x y z, its share of each of the three places})
# and the pieces (ironwork, stones, a chimneypiece's marble) start; how many of each there is room for
FP_AT, FP_VL, MAXVL, FP_BOX, MAXBOX = 8, 56, 6, 96, 72
_DEFS += (f"#define FP_AT {FP_AT}\n#define FP_BOX {FP_BOX}\n#define FP_VL {FP_VL}\n"
          + "".join(f"#define FP_{k} {i}\n" for i, k in enumerate(_FP)))

_SRC = HELPERS + _DEFS + r"""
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
__device__ __forceinline__ float4 sld(const float4* s, int l, int x, int y) {
    x = min(max(x, 0), GW - 1); y = min(max(y, 0), GH - 1); return s[(l * GH + y) * GW + x];
}
// the scalars at continuous cell coords; beyond the open sides and top it is room air
__device__ __forceinline__ float4 sbil(const float4* s, int l, float fx, float fy) {
    if (fx < 0.f || fx > (float)GW || fy < 0.f) return make_float4(0.f, 1.f, 0.f, 0.f);
    fx = fminf(fmaxf(fx - 0.5f, 0.f), GW - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), GH - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0, ux = 1.f - tx, uy = 1.f - ty;
    const float4* p = s + (l * GH + y0) * GW + x0;
    const float4 a = p[0], b = p[1], c = p[GW], d = p[GW + 1];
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
__device__ __forceinline__ float4 bil4(const float4* v, float fx, float fy, int W, int H) {
    fx = fminf(fmaxf(fx - 0.5f, 0.f), W - 1.001f); fy = fminf(fmaxf(fy - 0.5f, 0.f), H - 1.001f);
    const int x0 = (int)fx, y0 = (int)fy;
    const float tx = fx - x0, ty = fy - y0, ux = 1.f - tx, uy = 1.f - ty;
    const float4* p = v + y0 * W + x0;
    const float4 a = p[0], b = p[1], c = p[W], d = p[W + 1];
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

// ------------------------------------------------------------------ velocity step
// advect, buoyancy, draught, room turbulence, crack jets, damping
extern "C" __global__
void lf_vel(const float2* __restrict__ va, float2* __restrict__ vb, const float4* __restrict__ sc,
            const float2* __restrict__ geo, const float* __restrict__ P)
{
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
    r.y -= P[P_BUOY] * T * h;                                   // up is -y
    r.x += P[P_GUST0 + l] * (0.35f + 0.65f * (1.f - cy / VH)) * h;
    {                                                           // curl of a potential that drifts up and churns
        const float k = P[P_TURBK], t = P[P_TIME];
        // one pattern through the depth of the fire, each sheet a cut a little further along it: sheets 7 cm
        // apart move together in the big slow swirls (0.4 of a swirl's width between them) and not in the smaller
        const float zn = (zl_of(l) - zl_of(0)) * k * (0.5f * VW / DOMW);
        const unsigned sd = 911u;
        const float px = cx * k + 0.8f * zn, py = cy * k + 0.9f * t + 0.6f * zn,
                    qx = cx * k * 2.3f + 0.6f * t + 1.84f * zn, qy = cy * k * 2.3f + 2.1f * t + 1.38f * zn;
        const float e = 0.5f;
        const float dy = vnoise(px, py + e, sd) - vnoise(px, py - e, sd)
                       + 0.6f * (vnoise(qx, qy + e, sd + 5u) - vnoise(qx, qy - e, sd + 5u));
        const float dx = vnoise(px + e, py, sd) - vnoise(px - e, py, sd)
                       + 0.6f * (vnoise(qx + e, qy, sd + 5u) - vnoise(qx - e, qy, sd + 5u));
        r.x += P[P_TURB] * dy * h; r.y -= P[P_TURB] * dx * h;
    }
    if (P[P_TURB2] > 0.f && T > 0.03f) {
        // The third dimension's part.  A flat slice can't break its swirls into smaller ones (that takes vortex
        // stretching), so it runs smooth where a real flame is ragged.  The small quick eddies are put in: curl
        // noise at ~5.5 and ~2.7 cm, turning over in a few hundredths of a second, as strong as the gas is fast.
        const float t = P[P_TIME], rt = P[P_TURB2R];
        const unsigned sd = 4001u + 91u * l;
        // Four sizes (3.5, 2.2, 1.4 and 0.9 cm), each on a grid turned to its own angle and drifting its own way,
        // falling off as turbulence does (speed ~ size^1/3).  Two sizes on one upright grid (as it was) printed
        // their own period on fast tips: scallops 1.4 cm apart, the "ribbed" look, which only smear hid
        // (measured 21 Dec: ladder 10.9 with them, 3.3 without).
        const float SZ[4] = {9.0000f, 5.6000f, 3.5000f, 2.2000f}, CA[4] = {0.8776f, -0.1288f, -0.9710f, -0.4008f}, SA[4] = {0.4794f, 0.9917f, 0.2392f, -0.9162f};
        const float AM[4] = {0.8683f, 0.7413f, 0.6338f, 0.5429f}, UX[4] = {0.31f, -0.52f, 0.47f, -0.85f}, UY[4] = {0.95f, 1.10f, 1.31f, 1.35f};
        // ... and they ride with the gas.  A pattern that stands still while the gas streams through it at 3-6 m/s
        // prints a standing ripple on the flame (the scallops again: broadband alone left the ladder at 11).  So
        // the pattern is read where each bit of gas WAS when the pattern was last renewed, back along its own
        // velocity: two copies, renewed in turn every TR seconds and cross-faded, so neither is ever seen
        // stretched far (advected noise: Neyret 2003; the flow maps of water shaders).
        const float TR = 0.10f, ph = t / TR;
        float dx = 0.f, dy = 0.f, w2 = 0.f;
        for (int c = 0; c < 2; ++c) {
            const float pc = ph + 0.5f * c, cyc = floorf(pc), f = pc - cyc, wt = 1.f - fabsf(2.f * f - 1.f);
            const float ox = cx - v.x * f * TR, oy = cy - v.y * f * TR;
            const unsigned sc_ = sd + 977u * c + 131u * ((unsigned)cyc & 1023u);
            w2 += wt * wt;
            for (int o = 0; o < 4; ++o) {
                const float is = 1.f / SZ[o], e = 0.5f * is;
                const float u = (CA[o] * ox + SA[o] * oy) * is + UX[o] * rt * t, w = (CA[o] * oy - SA[o] * ox) * is + UY[o] * rt * t;
                const float gu = vnoise(u + e, w, sc_ + 3u * o) - vnoise(u - e, w, sc_ + 3u * o);
                const float gw = vnoise(u, w + e, sc_ + 3u * o) - vnoise(u, w - e, sc_ + 3u * o);
                const float k = wt * AM[o] * SZ[o];
                dx += k * (CA[o] * gu - SA[o] * gw); dy += k * (SA[o] * gu + CA[o] * gw);
            }
        }
        { const float nrm = rsqrtf(fmaxf(w2, 1e-4f)); dx *= nrm; dy *= nrm; }      // the same strength through the fade
        // (as strong as the gas is fast, up to 2 m/s: beyond that it would feed itself)
        const float sp = fminf(sqrtf(v.x * v.x + v.y * v.y), 2.0f / (DOMW / VW)) + 0.15f / (DOMW / VW);
        // ... and only once the gas is clear of the wood: a flame's foot is smooth and sits on its fuel, and it
        // breaks up as it climbs (geo.y = distance from the pile, scalar cells)
        // ... and goes on breaking up: a plume's turbulence grows with the distance it has risen, so the tips
        // flick where the body only wavers (owner, 21 Dec: "the top flickery parts should be more flickery")
        const float D2 = P[P_TURB2D] > 0.f ? P[P_TURB2D] : 41.f;
        const float up = (P[P_TURB2D] > 0.f ? smooth(0.2f * D2, D2, geo[si].y) : 1.f)
                       * (1.f + P[P_TURB2T] * smooth(D2, 3.f * D2, geo[si].y));
        const float a = P[P_TURB2] * rt * sp * smooth(0.03f, 0.25f, T) * up;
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
    {                                                           // still room air drags; the hot plume runs free
        const float dk = P[P_VDAMP] * __expf(-P[P_VCOLD] * (1.f - smooth(0.04f, 0.3f, T)) * h);
        r.x *= dk; r.y *= dk;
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
        r.x *= ks * __expf(-P[P_SPONGE] * fmaxf(et, 0.f) * h); r.y *= ks;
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
void lf_conf(const float2* __restrict__ vb, float2* __restrict__ va, const float4* __restrict__ sc,
             const float* __restrict__ P)
{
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

// divergence, less the expansion of the gas that burnt this step
extern "C" __global__
void lf_div(const float2* __restrict__ va, float* __restrict__ dv, const float4* __restrict__ sc,
            const float2* __restrict__ q, const float* __restrict__ P)
{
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
extern "C" __global__
void lf_jacobik(const float* __restrict__ p0, float* __restrict__ p1, const float* __restrict__ dv)
{
    __shared__ float A[JT * JT], B[JT * JT], Dv[JT * JT];
    const int bx = blockIdx.x * 16 - JK, by = blockIdx.y * 16 - JK;
    const int ylo = ((blockIdx.y * 16) / VH) * VH, yhi = ylo + VH;
    const int tid = threadIdx.y * 16 + threadIdx.x;
    for (int c = tid; c < JT * JT; c += 256) {
        const int gx = bx + c % JT, gy = by + c / JT;
        const bool in = gx >= 0 && gx < VW && gy >= ylo && gy < yhi;
        const float v = in ? p0[gy * VW + gx] : 0.f;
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
void lf_sca(const float4* __restrict__ sa, float4* __restrict__ sb, const float2* __restrict__ vel,
            const float* __restrict__ P)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= GW || yy >= GH * NL) return;
    const int l = yy / GH, y = yy - l * GH;
    const float h = P[P_H];
    const float2 u = svel(vel, l, x, y, P);
    sb[yy * GW + x] = sbil(sa, l, x + 0.5f - h * u.x, y + 0.5f - h * u.y);
}
// MacCormack, the correction (limited to what was upstream), then: fuel from the logs, burning, soot, cooling
extern "C" __global__
void lf_scb(const float4* __restrict__ sa, const float4* __restrict__ sb, float4* __restrict__ so,
            float2* __restrict__ qo, const float2* __restrict__ vel, const float2* __restrict__ geo,
            const float* __restrict__ P, const float4* __restrict__ gsm)
{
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
            const float mn = 1.f - __expf(-base * xz * h);
            F += (0.5f * (n0.x + n1.x) - F) * mn; O += (0.5f * (n0.y + n1.y) - O) * mn;
            T += (0.5f * (n0.z + n1.z) - T) * mn; S += (0.5f * (n0.w + n1.w) - S) * mn;
            rate -= base * xz;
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
// (x SMKSURF).  The fuel model is to supply this as a map (`gsm`, beside `geo`); until it does it is derived: the
// unlit patches of the seeping band, where the gas over them is cool.  At the merge, swap this body for a read of
// that map (lf_smoke calls it for the four scalar cells under each of its own).
__device__ __forceinline__ float surf_smoke(const float4* __restrict__ gsm, int i, float T) {
    const float4 g = gsm[i];                 // x: gas the wood gives off where nothing is alight; y: steam
    return g.x * (1.f - smooth(0.20f, 0.50f, T)) + g.y;
}
// One step: carried by the gas, made where flame goes out, thinned, drawn off.
extern "C" __global__
void lf_smoke(const float2* __restrict__ ma, float2* __restrict__ mo, const float4* __restrict__ sc,
              const float2* __restrict__ vel, const float2* __restrict__ geo, const float* __restrict__ P,
              const float4* __restrict__ gsm)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= VW || yy >= VH * NL) return;
    const int l = yy / VH, y = yy - l * VH, i = yy * VW + x;
    const float h = P[P_HSM];
    const float cx = x + 0.5f, cy = y + 0.5f;
    const int si = (l * GH + 2 * y) * GW + 2 * x;                // the four scalar cells under this one
    const float4 s0 = sc[si], s1 = sc[si + 1], s2 = sc[si + GW], s3 = sc[si + GW + 1];
    const float F = 0.25f * (s0.x + s1.x + s2.x + s3.x), O = 0.25f * (s0.y + s1.y + s2.y + s3.y),
                T = 0.25f * (s0.z + s1.z + s2.z + s3.z);
    if (geo[si].y < -1.f && geo[si + GW + 1].y < -1.f) { mo[i] = make_float2(0.f, 0.f); return; }   // inside the wood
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
    const float warm = smooth(0.04f, 0.30f, T);                  // in the plume it is carried whole; cooled, it spreads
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
    // warm plume it is spreading into still air, and goes faster
    const float thin = P[P_SMKTHIN] * (1.f + 2.5f * (1.f - warm));
    // the open faces: nothing pools against the top or drifts out at the sides into the room
    const float es = fmaxf(fmaxf(1.f - cx * (1.f / (0.10f * VW)), 1.f - (VW - cx) * (1.f / (0.10f * VW))), 0.f);
    const float et = fmaxf(1.f - cy * (1.f / (0.07f * VH)), 0.f);
    const float off = 8.f * es + 10.f * et;
    dark *= __expf(-(thin + off) * h); pale *= __expf(-(1.6f * thin + off) * h);
    mo[i] = make_float2(fminf(fmaxf(dark, 0.f), 6.f), fminf(fmaxf(pale, 0.f), 6.f));
}
// the drawn copy: twice as fine, through a cubic B-spline (no facets when the screen enlarges it again)
extern "C" __global__
void lf_smup(const float2* __restrict__ m, float2* __restrict__ mu)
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
}

// ------------------------------------------------------------------ emission per slice (2 x the scalar grid)
extern "C" __global__
void lf_emit(const float4* __restrict__ sc, const float2* __restrict__ q, float4* __restrict__ E,
             const float* __restrict__ L, const float* __restrict__ P, const float2* __restrict__ vel,
             const float2* __restrict__ geo)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= EW || yy >= EH * NL) return;
    const int l = yy / EH, y = yy - l * EH;
    const float fx = (x + 0.5f) * 0.5f - 0.5f, fy = (y + 0.5f) * 0.5f - 0.5f;
    const float x0f = floorf(fx), y0f = floorf(fy);
    const int x0 = (int)x0f, y0 = (int)y0f;
    const float tx = fx - x0f, ty = fy - y0f;
    float wx[4], wy[4];                                          // cubic B-spline: no facets under the steep ramp
    wx[0] = (1.f - tx) * (1.f - tx) * (1.f - tx) * (1.f / 6.f); wx[3] = tx * tx * tx * (1.f / 6.f);
    wx[1] = (3.f * tx * tx * tx - 6.f * tx * tx + 4.f) * (1.f / 6.f); wx[2] = 1.f - wx[0] - wx[1] - wx[3];
    wy[0] = (1.f - ty) * (1.f - ty) * (1.f - ty) * (1.f / 6.f); wy[3] = ty * ty * ty * (1.f / 6.f);
    wy[1] = (3.f * ty * ty * ty - 6.f * ty * ty + 4.f) * (1.f / 6.f); wy[2] = 1.f - wy[0] - wy[1] - wy[3];
    float F = 0.f, O = 0.f, T = 0.f, S = 0.f, Q = 0.f;
    #pragma unroll
    for (int j = 0; j < 4; ++j) {
        const int yj = min(max(y0 - 1 + j, 0), GH - 1);
        #pragma unroll
        for (int i = 0; i < 4; ++i) {
            const int xi = min(max(x0 - 1 + i, 0), GW - 1), k = (l * GH + yj) * GW + xi;
            const float4 a = sc[k];
            const float w = wx[i] * wy[j];
            F += w * a.x; O += w * a.y; T += w * a.z; S += w * a.w; Q += w * q[k].x;
        }
    }
    // nothing here to glow (every term below is exactly nought): most of a sheet, most of the time
    if (S <= 0.02f && Q <= 7.f && F <= 0.02f && T <= 0.3f) { E[yy * EW + x] = make_float4(0.f, 0.f, 0.f, T); return; }
    // A slice is not a projection: lit gas is seen through the burning sheet that wraps it, and the grid's own
    // temperature there is a smear of that sheet (the soot reads 1070-1350 K at every height).  The sheet's soot is
    // hottest where the gas is fresh off the wood and loses heat by its own glow as it climbs: gold low down, deep
    // orange and red at the tips and in pockets that have come away.  How fresh = how much fuel the gas still has.
    // ... or that it is burning right here: down a flame's sides the sheet is at the edge itself, hot and sharp.
    const float fresh = fmaxf(__powf(smooth(0.02f, P[P_YF], F), P[P_YSHAPE]), 0.8f * smooth(2.f, 12.f, Q));
    const float Tf = P[P_TTIP] + (P[P_THOT] - P[P_TTIP]) * fresh;
    const float in_flame = fmaxf(smooth(0.01f, 0.12f, F), smooth(0.5f, 3.f, Q)) * smooth(T_IGN, T_IGN + 0.12f, T);
    const float Tv = T + fmaxf(Tf - T, 0.f) * in_flame;
    const float3 c = lut(L, Tv);
    // soot glows as a black body does once it is thick enough to hide what is behind it: no brighter than that.
    // Soot that has strayed out of the flame into the air is cooler than any tip, and goes dark as steeply as
    // physics has it (the nearly flat ramp is for the flame; without this the strays show as a red fringe).
    // How much soot the eye looks through.  A tongue of flame is as deep as it is wide, and the slice knows only
    // its width: so the soot round about (1 and 2 cm off) stands for the depth.  The middle of a broad tongue is
    // then bright and runs to gold, its rim and any thin wisp are a thinner orange (owner, 21 Dec: "too
    // homogenously orange ... a local contrast / gamut issue").
    float col = S;
    if (P[P_DEPTH] > 0.f && S > 0.004f) {
        const float4* sl = sc + (size_t)l * GH * GW;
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
    const float pr = __powf(fmaxf(col, 0.f) * 2.f, P[P_CONTR]);
    float e = (1.f - __expf(-P[P_SOOTK] * pr)) * P[P_GAIN] * smooth(0.02f, 0.02f + P[P_RIM], S)
            * __expf(-P[P_EDGEK] * fmaxf(P[P_TTIP] - Tv, 0.f));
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
    const float b = P[P_BLUE] * foot * (sheet * fmaxf(jet, patch) + soft * patch);
    const float3 ch = lut(L, fmaxf(Tv, P[P_TTIP] + 0.75f * (P[P_THOT] - P[P_TTIP])));
    E[yy * EW + x] = make_float4(c.x * e + ch.x * sheet_e + 0.20f * b, c.y * e + ch.y * sheet_e + 0.42f * b,
                                 c.z * e + ch.z * sheet_e + b, T);
}

// The eye's persistence (owner, 21 Dec: it should look like real fire, not like filmed fire).  Flame gas moves
// 2-3 m/s, and the eye sums about a hundredth of a second: shown as frozen instants a frame apart it strobes.  So
// each point of the picture is the mean of what passed it in that time: taps back along the gas's own velocity
// (jittered per pixel and frame, so few taps give grain, not ghosts).  A film camera's 1/50 s would be twice as
// much: that is footage's smear, and not wanted.  The temperature (w, for the heat haze) is not smeared.
extern "C" __global__
void lf_shut(const float4* __restrict__ E, float4* __restrict__ Eo, const float2* __restrict__ vel,
             const float* __restrict__ P)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= EW || yy >= EH * NL) return;
    const int l = yy / EH, y = yy - l * EH;
    const float4 c = E[yy * EW + x];
    const float2 v = vbil(vel, l, (x + 0.5f) * 0.25f, (y + 0.5f) * 0.25f);
    const float dx = v.x * 4.f * P[P_SHUT], dy = v.y * 4.f * P[P_SHUT];           // emission px travelled, shutter open
    const float len = sqrtf(dx * dx + dy * dy);
    if (len < 1.5f || (c.w < 0.03f && c.x + c.y + c.z <= 0.f)) { Eo[yy * EW + x] = c; return; }   // slow, or cold dark air
    const int n = min(12, 2 + (int)(len * 0.34f));
    const float j = hash1((unsigned)x, (unsigned)yy, (unsigned)P[P_FRAME]);
    const float4* El = E + (size_t)l * EH * EW;
    float r = 0.f, g = 0.f, b = 0.f;
    for (int k = 0; k < n; ++k) {
        const float f = (k + j) / n - 0.5f;
        const float4 a = bil4(El, x + 0.5f - f * dx, y + 0.5f - f * dy, EW, EH);
        r += a.x; g += a.y; b += a.z;
    }
    const float q = 1.f / n;
    Eo[yy * EW + x] = make_float4(r * q, g * q, b * q, c.w);
}

// sparks: carried by the gas, falling a little, cooling; drawn as the streak they covered this frame
extern "C" __global__
void lf_sparks(float* __restrict__ sp, const float2* __restrict__ vel, float* __restrict__ E,
               const float* __restrict__ L, const float* __restrict__ P, const int n,
               const float4* __restrict__ sc, const float2* __restrict__ geo)
{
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
        float* e = E + 4 * ((l * EH + py) * EW + px);
        const float w00 = wgt * (1.f - tx) * (1.f - ty), w10 = wgt * tx * (1.f - ty);
        const float w01 = wgt * (1.f - tx) * ty, w11 = wgt * tx * ty;
        atomicAdd(e, c.x * w00); atomicAdd(e + 1, c.y * w00); atomicAdd(e + 2, c.z * w00);
        atomicAdd(e + 4, c.x * w10); atomicAdd(e + 5, c.y * w10); atomicAdd(e + 6, c.z * w10);
        e += 4 * EW;
        atomicAdd(e, c.x * w01); atomicAdd(e + 1, c.y * w01); atomicAdd(e + 2, c.z * w01);
        atomicAdd(e + 4, c.x * w11); atomicAdd(e + 5, c.y * w11); atomicAdd(e + 6, c.z * w11);
    }
}

// ------------------------------------------------------------------ the glow chain (screen space)
// level 0: the three slices' emission, summed where each falls on the screen (a 4 x 4 box of each)
extern "C" __global__
void lf_pre(const float4* __restrict__ E, float4* __restrict__ b, const int W, const int H,
            const float4* __restrict__ g2, const int GWd, const int GHt, const float* __restrict__ P)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    float4 m = make_float4(0.f, 0.f, 0.f, 0.f);
    float vis[NL];                                              // what is hidden behind a log glows on nothing
    for (int l = 0; l < NL; ++l) vis[l] = 0.f;
    for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
        const int gx = min((int)((x + 0.25f + 0.5f * i) * GWd / W), GWd - 1);
        const int gy = min((int)((y + 0.25f + 0.5f * j) * GHt / H), GHt - 1);
        const float4 g = g2[gy * GWd + gx];
        for (int l = 0; l < NL; ++l) vis[l] += 0.25f * SLW * slice_vis(g, zl_of(l));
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
                const float4 a = bil4(E + l * EH * EW, fx, fy, EW, EH);
                m.x += vis[l] * a.x; m.y += vis[l] * a.y; m.z += vis[l] * a.z; m.w += vis[l] * a.w;
            }
        }
    }
    b[y * W + x] = make_float4(0.25f * m.x, 0.25f * m.y, 0.25f * m.z, 0.25f * m.w);
}
__device__ __forceinline__ void blur_level(const float4* src, int sw, int sh, float4* dst, int W, int H, float add) {
    FOR_CELLS {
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
// down the mips and back up in ONE block (they are tiny); each level ends as itself plus every coarser one,
// which is an inverse-square pool of light.  Then the fire's light at three places, for the scene.
extern "C" __global__ void __launch_bounds__(1024)
lf_chain(float4* b0, float4* b1, float4* b2, float4* b3, float4* b4, float4* b5, const int* __restrict__ sz,
         float4* phi, const float* __restrict__ P)
{
    blur_level(b0, sz[0], sz[1], b1, sz[2], sz[3], 0.f); __syncthreads();
    blur_level(b1, sz[2], sz[3], b2, sz[4], sz[5], 0.f); __syncthreads();
    blur_level(b2, sz[4], sz[5], b3, sz[6], sz[7], 0.f); __syncthreads();
    blur_level(b3, sz[6], sz[7], b4, sz[8], sz[9], 0.f); __syncthreads();
    blur_level(b4, sz[8], sz[9], b5, sz[10], sz[11], 0.f); __syncthreads();
    blur_level(b5, sz[10], sz[11], b4, sz[8], sz[9], 1.f); __syncthreads();
    blur_level(b4, sz[8], sz[9], b3, sz[6], sz[7], 1.f); __syncthreads();
    blur_level(b3, sz[6], sz[7], b2, sz[4], sz[5], 1.f); __syncthreads();
    blur_level(b2, sz[4], sz[5], b1, sz[2], sz[3], 1.f); __syncthreads();
    if (threadIdx.x < 3 && threadIdx.y == 0) {
        const int c = threadIdx.x;
        phi[c] = bil4(b3, P[P_CU0 + 2 * c] * sz[6], P[P_CV0 + 2 * c] * sz[7], sz[6], sz[7]);
    }
}

// ------------------------------------------------------------------ the pile (static pre-pass)
struct Hit { float t; float3 n; float s; float rho; int cap; };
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
// the bed's map at a place on the floor
__device__ __forceinline__ float4 bsamp(const float4* __restrict__ bed, float x, float z) {
    return bil4(bed, (x - BEDX0) * (BW / BEDW), (z - BEDZ0) * (BD / BEDD), BW, BD);
}
// the gas at a point in the room: between the slices it lies between, the nearest beyond them
__device__ __forceinline__ float4 gas_at(const float4* __restrict__ sc, float3 q) {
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
             const float* __restrict__ LG, const float* __restrict__ LX, const float4* __restrict__ sc,
             const float2* __restrict__ vel, const float4* __restrict__ phi, const float4* __restrict__ bed,
             const float* __restrict__ P)
{
    const int iu = blockIdx.x * blockDim.x + threadIdx.x, yy = blockIdx.y * blockDim.y + threadIdx.y;
    if (iu >= NU || yy >= NV * MAX_LOGS) return;
    const int j = yy / NV, iv = yy - j * NV, i = yy * NU + iu;
    const float* G = LG + 8 * j;
    const float r0 = LX[4 * j];
    float4 a = A0[i];
    if (G[7] <= 0.f || r0 <= 0.f) { A1[i] = a; return; }
    float4 b = B[i], c = C[i];
    float3 e1, e2; log_frame(G, &e1, &e2);
    const float3 w = f3(G[3], G[4], G[5]);
    const float ang = ((iv + 0.5f) / NV - 0.5f) * 6.2831853f;
    const float3 n = add3(mul3(e1, cosf(ang)), mul3(e2, sinf(ang)));
    const float3 p = add3(add3(f3(G[0], G[1], G[2]), mul3(w, (iu + 0.5f) / NU * G[6])), mul3(n, G[7]));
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
    for (int k = 0; k < ns && h > 0.f; ++k) {
        const float ci = P[P_FCMIN] + (1.f - P[P_FCMIN]) * __expf(-P[P_FCR] * ch * r0);
        float rate = m > 0.f ? P[P_FK0] * smooth(0.09f, 0.30f, Ts) * ci * gr * (1.f - W) : 0.f;   // m / s of wood
        rate = fminf(rate, m * r0 / h);
        // the char burns where it is hot and has air: less in still air, under ash, or behind the gas coming out
        const float Oe = fmaxf(c.w, 0.3f * enc) * (0.3f + 0.7f * smooth(0.05f, 0.8f, c.z)) * __expf(-ash * (1.f / 0.4f))
                       * (1.f - 0.7f * smooth(0.2f, 1.3f, rate / rref));
        const float ox = ch > 0.f ? smooth(0.26f, 0.48f, Ts) * Oe : 0.f;
        const float rox = fminf(P[P_FKC] * ox, ch * r0 / h);
        m = fmaxf(m - rate * h / r0, 0.f);
        ch = fmaxf(ch + (P[P_FKAP] * rate - rox) * h / r0, 0.f);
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
    A1[i] = make_float4(Ts, m, ch, W);
    B[i] = b; C[i] = c;
}

// the ember bed: char that has dropped from the logs, glowing where it is hot and has air, going to ash
extern "C" __global__
void lf_bed(const float4* __restrict__ b0, float4* __restrict__ b1, const float* __restrict__ LG,
            const float4* __restrict__ A, const float4* __restrict__ B, const float4* __restrict__ phi,
            const float* __restrict__ P)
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
    float Tk = 0.f, shed = 0.f;
    if (cover > 0.f) {
        float u, v; float3 nn;
        log_uv(LG + 8 * k, q, &u, &v, &nn);
        const float4 sa = fsamp(A, k, u, v), sb = fsamp(B, k, u, v);
        Tk = sa.x;
        shed = cover * P[P_FSHED] * (sb.y + 0.25f * smooth(0.03f, 0.2f, sa.z));      // bits of char come away
    }
    const int dj = (int)P[P_FDROPJ];                                 // a log that has just gone: what was left of it
    if (dj >= 0 && LG[8 * dj + 7] > 0.f) {
        const float dd = fminf(fminf(log_sdf(LG + 8 * dj, f3(x, 0.02f, z)), log_sdf(LG + 8 * dj, f3(x, 0.07f, z))),
                               log_sdf(LG + 8 * dj, f3(x, 0.13f, z)));
        const float fp = 1.f - smooth(0.f, 0.03f, dd);
        s.y += 0.8f * fp; s.z *= 1.f - 0.5f * fp; s.x = fmaxf(s.x, 0.5f * fp);      // (fresh char over the ash)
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
        const float Oe = (1.f - 0.55f * cover) * __expf(-ash * (1.f / 0.6f)) * smooth(0.f, 0.15f, ch);
        const float ox = smooth(0.26f, 0.48f, T) * Oe;
        const float rox = fminf(P[P_FKCB] * ox, ch / h);
        ch = fminf(ch + (shed - rox) * h, 1.8f * win);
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
extern "C" __global__
void lf_fsum(const float4* __restrict__ A, const float4* __restrict__ B, const float* __restrict__ LG,
             const float4* __restrict__ bed, float* __restrict__ out, const float* __restrict__ P)
{
    const int j = blockIdx.x * blockDim.x + threadIdx.x;
    if (j > MAX_LOGS) return;
    float* o = out + 16 * j;
    for (int k = 0; k < 16; ++k) o[k] = 0.f;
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
    float d = 1e9f; int jm = -1;
    for (int j = 0; j < MAX_LOGS; ++j) {
        if (LG[8 * j + 7] <= 0.f) continue;
        const float dj = log_sdf(LG + 8 * j, p);
        if (dj < d) { d = dj; jm = j; }
    }
    float w = 0.f, wc = 0.f;
    float4 sm = make_float4(0.f, 0.f, 0.f, 0.f);
    if (jm >= 0 && d > 0.f && d < 0.03f) {
        float u, v; float3 n;
        log_uv(LG + 8 * jm, p, &u, &v, &n);
        const float4 a = fsamp(A, jm, u, v), b = fsamp(B, jm, u, v), c = fsamp(C, jm, u, v);
        const float bd = d * (1.f / 0.009f), band = __expf(-bd * bd);
        const float up = P[P_FUNDER] + (1.f - P[P_FUNDER]) * smooth(-0.5f, 0.45f, n.y);   // gas finds its way up
        // ... and from spots (cracks, ends, where the char has opened): a tongue from each, dark between; given
        // off evenly it comes up as a curtain and draws as a slab (owner, 21 Dec: "MUCH too block colour")
        const float n3 = vnoise((p.x - DOMX0) * P[P_VENTX] + 11.3f * l, P[P_TIME] * 0.27f + 1.7f * l,
                                (unsigned)P[P_SEED] + 131u * l + 13u);
        w = band * up * b.x * P[P_FVIG] * (1.f - P[P_VENT] + P[P_VENT] * 2.4f * smooth(0.50f, 0.60f, n3));
        wc = band * b.y * P[P_FCOG];
        sm = make_float4(band * b.x * (1.f - smooth(0.22f, 0.45f, c.x)), band * b.w, a.x, 0.f);
    }
    if (p.y < 0.03f && d > 0.f) {                                 // the bed: its lumps stand a few cm deep
        const float4 bs = bsamp(bed, p.x, z);
        const float bw = (1.f - smooth(0.012f, 0.03f, p.y)) * smooth(0.f, 0.02f, d);
        const float wb = P[P_FCOG] * bs.w * bw;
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
__device__ bool fp_piece_hit(const float* __restrict__ B, const float3 o, const float3 d, const float tmax,
                             float* tt, float3* nn)
{
    const int shape = (int)B[7] % 10;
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
// What a built surface is made of: its colour unlit, the way its relief turns it, its polish (0 = none).
// (a, b) = where on it, metres (along and up; on a floor, across and back); ta, tb the ways those run; var = which
// piece (0..1).  The kinds are MATS on the host side.
__device__ void fp_matl(const int mat, const float a, const float b, const float3 ta, const float3 tb, const float var,
                        const float* __restrict__ FP, const unsigned seed, float3* alb, float3* n, float* gloss)
{
    float3 c = f3(0.05f, 0.05f, 0.05f);
    float ba = 0.f, bb = 0.f, gl = 0.f, id = 0.f, sa = 0.f, sb = 0.f;
    const float tex = fbm(a * 40.f, b * 40.f, seed + 102u);
    const float g1 = fbm(a * 170.f, b * 170.f, seed + 203u) - 0.5f, g2 = fbm(a * 170.f + 9.f, b * 170.f, seed + 204u) - 0.5f;
    if (mat == 0) {                                              // brick, sooty (the plain hearth's)
        const float e = fp_bond(a, b, 0.225f, 0.075f, 0.5f, seed + 101u, &id, &sa, &sb);
        const float mortar = 1.f - smooth(0.004f, 0.008f, e + 0.002f * (fbm(a * 60.f, b * 60.f, seed + 100u) - 0.5f));
        c = mix3(mul3(f3(0.060f, 0.034f, 0.025f), (0.7f + 0.45f * id) * (0.6f + 0.7f * tex)),
                 mul3(f3(0.052f, 0.047f, 0.043f), 0.6f + 0.6f * tex), 0.8f * mortar);
        ba = sa * 0.5f * mortar; bb = sb * 0.5f * mortar;
    } else if (mat == 1) {                                       // dressed stone in big courses
        const float e = fp_bond(a, b, 0.62f, 0.31f, 0.42f, seed + 211u, &id, &sa, &sb);
        const float joint = 1.f - smooth(0.003f, 0.008f, e + 0.004f * (tex - 0.5f));
        const float stain = fbm(a * 3.f, b * 3.f, seed + 212u);
        c = mul3(f3(0.25f, 0.225f, 0.18f), (0.72f + 0.4f * id) * (0.6f + 0.6f * tex) * (0.55f + 0.7f * stain));
        c = mix3(c, mul3(f3(0.16f, 0.15f, 0.135f), 0.6f + 0.6f * tex), 0.85f * joint);
        ba = sa * 0.7f * joint + 0.5f * g1; bb = sb * 0.7f * joint + 0.5f * g2;
    } else if (mat == 2) {                                       // firebrick: buff, crazed by the heat
        const float e = fp_bond(a, b, 0.23f, 0.076f, 0.5f, seed + 213u, &id, &sa, &sb);
        const float joint = 1.f - smooth(0.003f, 0.006f, e + 0.002f * (tex - 0.5f));
        c = mul3(f3(0.27f, 0.205f, 0.125f), (0.7f + 0.4f * id) * (0.6f + 0.6f * tex));
        c = mix3(c, mul3(f3(0.13f, 0.12f, 0.105f), 0.6f + 0.6f * tex), 0.85f * joint);
        ba = sa * 0.5f * joint + 0.3f * g1; bb = sb * 0.5f * joint + 0.3f * g2;
    } else if (mat == 3) {                                       // cast iron, black-leaded
        c = mul3(f3(0.020f, 0.020f, 0.022f), 0.75f + 0.5f * tex);
        ba = 0.22f * g1; bb = 0.22f * g2; gl = 0.55f;
    } else if (mat == 4) {                                       // glazed tiles, six inches square, pressed in relief
        const float s = 0.1524f, av = a / s, bv = b / s;
        const float fa = av - floorf(av), fb = bv - floorf(bv);
        id = hash1((int)floorf(av), (int)floorf(bv), seed + 221u);
        const float e = fminf(fminf(fa, 1.f - fa), fminf(fb, 1.f - fb)) * s;
        const float joint = 1.f - smooth(0.0010f, 0.0024f, e), bev = 1.f - smooth(0.0024f, 0.008f, e);
        const float h0 = fp_tile_h(fa - 0.5f, fb - 0.5f);
        const float hx = fp_tile_h(fa - 0.5f + 0.012f, fb - 0.5f) - h0, hy = fp_tile_h(fa - 0.5f, fb - 0.5f + 0.012f) - h0;
        // (the glaze runs off the relief and pools in the hollows: paler on the one, deeper in the other)
        c = mul3(f3(FP[FP_TINT], FP[FP_TINT + 1], FP[FP_TINT + 2]), (0.55f + 0.7f * h0) * (0.85f + 0.3f * id));
        c = mix3(c, f3(0.03f, 0.027f, 0.024f), joint);
        ba = -0.55f * hx + (fa < 0.5f ? 1.f : -1.f) * 0.5f * bev + 0.03f * g1;
        bb = -0.55f * hy + (fb < 0.5f ? 1.f : -1.f) * 0.5f * bev + 0.03f * g2;
        gl = 1.1f * (1.f - joint);
    } else if (mat == 5) {                                       // white marble, polished
        // (statuary marble: all but white, clouded, with a few faint grey veins that run one way and fray)
        const float w1 = fbm(a * 2.2f, b * 2.2f, seed + 231u), w2 = fbm(a * 2.2f + 5.f, b * 2.2f + 3.f, seed + 232u);
        const float q = (a * 0.8f + b * 0.6f) * 2.6f + 3.2f * w1;
        const float v1 = fabsf(2.f * fbm(q, (b * 0.8f - a * 0.6f) * 0.7f + 1.5f * w2, seed + 233u) - 1.f);
        const float vein = smooth(0.14f, 0.f, v1) * smooth(0.35f, 0.7f, w2) * (0.5f + 0.5f * tex);
        const float cloud = fbm(a * 6.f + 3.f * w2, b * 6.f + 3.f * w1, seed + 234u);
        c = mix3(mul3(f3(0.74f, 0.72f, 0.68f), 0.74f + 0.26f * cloud), f3(0.42f, 0.43f, 0.45f), 0.55f * vein);
        gl = 0.5f;
    } else if (mat == 6) {                                       // flagstones
        const float e = fp_bond(a, b, 0.74f, 0.47f, 0.37f, seed + 241u, &id, &sa, &sb);
        const float joint = 1.f - smooth(0.004f, 0.012f, e + 0.006f * (tex - 0.5f));
        const float worn = fbm(a * 6.f, b * 6.f, seed + 242u);
        c = mul3(f3(0.215f, 0.20f, 0.175f), (0.65f + 0.5f * id) * (0.6f + 0.6f * tex) * (0.7f + 0.5f * worn));
        c = mix3(c, mul3(f3(0.07f, 0.065f, 0.06f), 0.6f + 0.6f * tex), 0.9f * joint);
        ba = sa * 0.6f * joint + 0.35f * g1; bb = sb * 0.6f * joint + 0.35f * g2;
    } else if (mat == 7) {                                       // trodden earth; grass further from the fire
        const float m1 = fbm(a * 5.f, b * 5.f, seed + 251u), m2 = fbm(a * 23.f, b * 23.f, seed + 252u);
        const float grass = smooth(0.85f, 1.5f, sqrtf(a * a + b * b) + 0.7f * (m1 - 0.5f)) * smooth(0.3f, 0.55f, m2);
        c = mul3(f3(0.155f, 0.115f, 0.078f), (0.5f + 0.9f * m1) * (0.6f + 0.8f * (g1 + 0.5f)));
        c = mix3(c, mul3(f3(0.045f, 0.075f, 0.022f), 0.5f + 1.0f * (g2 + 0.5f)), 0.85f * grass);
        const float peb = smooth(0.72f, 0.80f, vnoise(a * 55.f, b * 55.f, seed + 253u));      // small stones, twigs
        c = mix3(c, f3(0.20f, 0.19f, 0.17f), 0.6f * peb * (1.f - grass));
        ba = 1.3f * g1 + 0.8f * (m2 - 0.5f) + 1.5f * grass * (vnoise(a * 260.f, b * 60.f, seed + 254u) - 0.5f);
        bb = 1.3f * g2 + 0.8f * (fbm(a * 23.f + 5.f, b * 23.f, seed + 255u) - 0.5f);
    } else if (mat == 8) {                                       // a field stone
        const float sp = vnoise(a * 310.f, b * 310.f, seed + 261u), bl = fbm(a * 9.f + 7.f * var, b * 9.f, seed + 262u);
        c = mul3(f3(0.40f, 0.375f, 0.34f), (0.6f + 0.5f * var) * (0.55f + 0.5f * bl + 0.35f * (sp - 0.5f)));
        c = mix3(c, mul3(f3(0.10f, 0.13f, 0.06f), 0.6f + 0.8f * tex), 0.5f * smooth(0.58f, 0.72f, fbm(a * 14.f, b * 14.f + 3.f * var, seed + 263u)));
        ba = 1.6f * (fbm(a * 17.f + 3.f * var, b * 17.f, seed + 264u) - 0.5f) + 0.5f * g1;
        bb = 1.6f * (fbm(a * 17.f, b * 17.f + 3.f * var, seed + 265u) - 0.5f) + 0.5f * g2;
    } else if (mat == 9) {                                       // polished steel
        c = mul3(f3(0.20f, 0.20f, 0.21f), 0.9f + 0.2f * tex); ba = 0.05f * g1; bb = 0.05f * g2; gl = 1.6f;
    } else if (mat == 10) {                                      // brass
        c = mul3(f3(0.42f, 0.27f, 0.085f), 0.9f + 0.2f * tex); ba = 0.05f * g1; bb = 0.05f * g2; gl = 1.6f;
    } else if (mat == 11) {                                      // a plastered wall
        c = mul3(f3(0.36f, 0.34f, 0.30f), 0.85f + 0.3f * fbm(a * 4.f, b * 4.f, seed + 271u));
        ba = 0.1f * g1; bb = 0.1f * g2;
    } else if (mat == 12) {                                      // black slate or marble, polished
        const float v1 = fabsf(2.f * fbm(a * 4.f + 2.f * tex, b * 4.f, seed + 281u) - 1.f);
        c = mix3(mul3(f3(0.028f, 0.028f, 0.030f), 0.8f + 0.4f * tex), f3(0.25f, 0.25f, 0.24f), 0.5f * smooth(0.05f, 0.f, v1));
        gl = 1.0f;
    } else if (mat == 13) {                                      // hearth tiles: red and black quarries, set square
        const float s = 0.108f, av = a / s, bv = b / s;
        const float fa = av - floorf(av), fb = bv - floorf(bv);
        const int ia = (int)floorf(av), ib = (int)floorf(bv);
        id = hash1(ia, ib, seed + 291u);
        const float e = fminf(fminf(fa, 1.f - fa), fminf(fb, 1.f - fb)) * s;
        const float joint = 1.f - smooth(0.0012f, 0.003f, e);
        c = ((ia + ib) & 1) ? mul3(f3(0.30f, 0.105f, 0.055f), (0.8f + 0.4f * id) * (0.7f + 0.5f * tex))
                            : mul3(f3(0.06f, 0.048f, 0.042f), 0.8f + 0.4f * id);
        c = mix3(c, f3(0.09f, 0.085f, 0.08f), joint);
        ba = (fa < 0.5f ? 1.f : -1.f) * 0.4f * joint + 0.06f * g1; bb = (fb < 0.5f ? 1.f : -1.f) * 0.4f * joint + 0.06f * g2;
        gl = 0.35f * (1.f - joint);
    } else if (mat == 14) {                                      // wrought iron: hammered, scaled, a little rust
        const float rust = smooth(0.55f, 0.75f, fbm(a * 30.f + 11.f * var, b * 30.f, seed + 301u));
        c = mix3(mul3(f3(0.026f, 0.024f, 0.023f), 0.7f + 0.6f * tex), f3(0.075f, 0.036f, 0.018f), 0.6f * rust);
        ba = 0.5f * (fbm(a * 70.f, b * 70.f, seed + 302u) - 0.5f) + 0.3f * g1;
        bb = 0.5f * (fbm(a * 70.f + 4.f, b * 70.f, seed + 303u) - 0.5f) + 0.3f * g2;
        gl = 0.25f * (1.f - rust);
    } else if (mat == 15) {                                      // painted joinery
        c = mul3(f3(0.52f, 0.50f, 0.44f), 0.92f + 0.16f * fbm(a * 2.f, b * 30.f, seed + 311u));
        ba = 0.04f * g1; bb = 0.04f * g2; gl = 0.25f;
    } else if (mat == 16) {                                      // Siena marble: yellow, clouded, veined violet and white
        const float w1 = fbm(a * 3.1f, b * 3.1f, seed + 321u), w2 = fbm(a * 3.1f + 4.f, b * 3.1f + 7.f, seed + 322u);
        const float v1 = fabsf(2.f * fbm(a * 5.f + 2.5f * w1, b * 5.f + 2.5f * w2, seed + 323u) - 1.f);
        const float cloud = fbm(a * 9.f + 2.f * w2, b * 9.f + 2.f * w1, seed + 324u);
        c = mul3(f3(0.56f, 0.36f, 0.115f), 0.7f + 0.5f * cloud);
        c = mix3(c, f3(0.20f, 0.12f, 0.11f), 0.7f * smooth(0.10f, 0.f, v1) * smooth(0.3f, 0.6f, w2));
        c = mix3(c, f3(0.66f, 0.60f, 0.50f), 0.5f * smooth(0.62f, 0.8f, w1));
        gl = 0.5f;
    }
    *alb = c; *gloss = gl;
    *n = norm3(add3(*n, add3(mul3(ta, ba), mul3(tb, bb))));
}
// Is the light at L hidden from p by the place itself: the surround's front, the inner plate (all the way), the
// ironwork and the stones (nearly)?  -> the share of it that arrives.  A grate's floor is a grid of bars running
// back to front (GRIDP their pitch, GRIDW their width, GRIDT their depth; no pitch: a plate): it passes its open
// share, less as the light slants across the bars.  The bars' own shadows show only where the glow's size (GLOWS)
// seen through a gap from as far below the bars as the lit thing is, over the glow's height above them (GLOWH),
// is narrower than the gap: under a bed lying on its bars that is millimetres, and lower down it is an even light.
__device__ float fp_shadow(const float* __restrict__ FP, const float3 p, const float3 L)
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
    for (int b = 0; b < nb; ++b) {
        float tt; float3 nn;
        const float* B = FP + FP_BOX + 8 * b;
        const int sc = (int)B[7];
        if (sc % 10 == 6) {                                      // a slotted plate: what its slots let through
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
    return share;
}
// What a ray that has missed the logs, the embers and the ironwork comes to: the bed, the hearth, a cheek, the
// plate, the surround's front, the fireback; outdoors, the ground or the night.
__device__ void fp_place(const float3 o, const float3 d, const float* __restrict__ FP, const unsigned seed,
                         const float* __restrict__ LG, const int nl, float3* Po, float3* no, float3* albo,
                         float* code, float* su, float* sv, float* ao, float* d4, float* gloss)
{
    const float u = d.x, v = d.y;
    const float z0 = FP[FP_Z0], w0 = FP[FP_W0], z1 = FP[FP_Z1], w1 = FP[FP_W1], z2 = FP[FP_Z2], w2 = FP[FP_W2];
    const float fy = FP[FP_FY];
    const bool built = w2 < 1e3f;
    float t = 1e9f, sgn = 1.f, slope = 0.f, za = 0.f;
    int what = -1;                    // 0 fireback, 1 2 a cheek (behind, before the plate), 3 plate, 4 front, 5 hearth, 6 bed
    if (v < 0.f) {
        const float tb = -o.y / v, bx = o.x + u * tb, bz = o.z - tb;
        if (fy > -1e-4f || (fabsf(bx) < FP[FP_BEDW] && bz > FP[FP_BEDZ0] && bz < FP[FP_BEDZ1])) { t = tb; what = 6; }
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
    if (in && FP[FP_HASBACK] > 0.5f && o.z - z0 < t) { t = o.z - z0; what = 0; }
    float3 P = add3(o, mul3(d, fminf(t, 60.f))), n = f3(0.f, 0.f, 1.f), alb = f3(0.f, 0.f, 0.f);
    float gl = 0.f;
    *code = 0.f; *su = 0.f; *sv = 0.f; *ao = 1.f; d4[0] = 0.f; d4[1] = 0.f; d4[2] = 0.f; d4[3] = 0.f;
    if (what >= 5) {
        P.y = what == 6 ? 0.f : fy;
        n = f3(0.f, 1.f, 0.f);
        const bool outside = built && P.z > z2;
        float3 fa;
        fp_matl((int)FP[outside ? FP_MHEARTH : FP_MFLOOR], P.x, P.z, f3(1.f, 0.f, 0.f), f3(0.f, 0.f, 1.f), 0.5f, FP, seed, &fa, &n, &gl);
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
            gl *= 1.f - dust;
        }
        // where the hearth meets the walls it is darker (and, inside, sooty)
        if (built) {
            const float wz = P.z > z1 ? w1 + (w2 - w1) * (P.z - z1) / fmaxf(z2 - z1, 1e-4f) : w0 + (w1 - w0) * (P.z - z0) / fmaxf(z1 - z0, 1e-4f);
            const float dw = outside ? P.z - z2 + fmaxf(w2 - fabsf(P.x), 0.f) : fminf(wz - fabsf(P.x), P.z - z0);
            alb = mul3(alb, 0.6f + 0.4f * smooth(0.f, 0.10f, dw));
        }
    } else if (what >= 0) {
        float a = P.x, shade = 1.f, soot = 0.f;
        const float b = P.y - fy, sr = FP[FP_SOOTR];
        float3 ta = f3(1.f, 0.f, 0.f);
        int mat = (int)FP[FP_MBACK];
        const float smudge = 0.4f * (fbm(P.x * 5.f + P.z * 3.f, P.y * 5.f, seed + 103u) - 0.5f);
        if (what == 0) {
            const float sx = P.x / (0.5f * sr), sy = (P.y - 0.05f) / (0.75f * sr);
            soot = smooth(1.15f, 0.25f, sqrtf(sx * sx + sy * sy) + smudge);
        } else if (what <= 2) {
            const float k = rsqrtf(1.f + slope * slope);
            n = f3(-sgn * k, 0.f, slope * k);
            ta = f3(sgn * slope * k, 0.f, k);
            a = (P.z - za) / k + 3.1f * sgn + (what == 2 ? 7.7f : 0.f);
            mat = (int)FP[what == 1 ? FP_MCHA : FP_MCHB];
            const float sx = (P.z - z0) / (0.6f * sr), sy = (P.y - 0.05f) / (0.9f * sr);
            if (what == 1) soot = smooth(1.15f, 0.25f, 0.2f + sqrtf(sx * sx + sy * sy) + smudge);
        } else if (what == 3) {                                  // the plate: a bead round its opening
            mat = (int)FP[FP_MPLATE];
            const float e = fmaxf(fabsf(P.x) - w1, P.y - FP[FP_H1]);
            shade = 1.f - 0.5f * smooth(0.012f, 0.f, fabsf(e - 0.02f));
        } else {                                                 // the front: slips, then the jambs, then the wall
            const float e = fmaxf(fabsf(P.x) - w2, P.y - FP[FP_H2]), b1 = FP[FP_BAND1], b2 = b1 + FP[FP_BAND2];
            mat = (int)FP[e < b1 ? FP_MFRONT : (e < b2 ? FP_MSURR : FP_MWALL)];
            if (e >= b1 && e < b2) a += 13.7f;                   // (the jambs are other pieces of stone than the slips)
            shade = (1.f - 0.6f * smooth(0.006f, 0.f, fabsf(e - b1))) * (1.f - 0.6f * smooth(0.008f, 0.f, fabsf(e - b2)))
                  * (1.f - 0.35f * smooth(0.02f, 0.f, e));
            if (FP[FP_CARVED] > 0.5f) {
                // (a carved chimneypiece: its slips are moulded, a bead at the arris, the ground standing 7 mm proud
                // of them with an ogee; the shape is in the way the face turns, not drawn on)
                shade = 1.f;
                if (e < b1 + 0.004f) {
                    const float k0 = (e - 0.009f) / 0.007f, k1 = (e + 0.0012f - 0.009f) / 0.007f;
                    const float h0 = 0.005f * sqrtf(fmaxf(1.f - k0 * k0, 0.f)) + 0.0035f * (1.f - cosf(3.14159f * smooth(b1 - 0.014f, b1, e)));
                    const float h1 = 0.005f * sqrtf(fmaxf(1.f - k1 * k1, 0.f)) + 0.0035f * (1.f - cosf(3.14159f * smooth(b1 - 0.014f, b1, e + 0.0012f)));
                    const float dh = (h1 - h0) / 0.0012f;
                    if (fabsf(P.x) - w2 > P.y - FP[FP_H2]) n = norm3(f3(-(P.x > 0.f ? dh : -dh), 0.f, 1.f));
                    else n = norm3(f3(0.f, -dh, 1.f));
                }
            }
        }
        fp_matl(mat, a, b, ta, f3(0.f, 1.f, 0.f), 0.5f, FP, seed, &alb, &n, &gl);
        soot *= FP[FP_SOOT];
        alb = mul3(alb, (1.f - 0.93f * soot) * shade * (0.55f + 0.45f * smooth(0.f, 0.12f, b)));
        gl *= 1.f - soot;
    }
    *Po = P; *no = n; *albo = alb; *gloss = gl;
}
// ------------------------------------------------------------------ the fireplace (style): end

// CP: cam x y z, tan half height, aspect, shift, seed.  LT: 15 light points (3 places x 4, then 3 in the embers).
// code: 0 the fireback, -1 the hearth floor (su, sv = where on the bed), j + 1 a log's side, j + 1.5 its end
// (su, sv = where on its fuel map).  d4: for wood {crack, block id, where ash settles (an end: its charred
// rim), hot spot}; for the floor {where an ember shows, lump id, lump, hot spot}.
struct Surf { float3 alb; float z; float G4[4]; float code, su, sv, ao; float d4[4]; };
//@fp copy begin
__device__ void pile_sample(const float u, const float v, const float* __restrict__ LG, const int nl,
                            const float* __restrict__ CP, const float* __restrict__ LT,
                            const float4* __restrict__ FA, const float* __restrict__ CO, const int nco, Surf* out)
{
    const float3 o = f3(CP[0], CP[1], CP[2]);
    const unsigned seed = (unsigned)CP[6];
    const float3 d = f3(u, v, -1.f);

    Hit best; best.t = 1e9f; int who = -1;
    for (int j = 0; j < nl; ++j) {                              // each log's outline wavers on its own
        if (LG[8 * j + 7] <= 0.f) continue;
        const float wx = (fbm(u * 34.f + 13.1f * j, v * 34.f, seed + 3u * j) - 0.5f) * 0.0042f
                       + (vnoise(u * 210.f, v * 210.f + 7.7f * j, seed + 5u) - 0.5f) * 0.0011f;
        const float wy = (fbm(u * 34.f, v * 34.f + 9.3f * j, seed + 3u * j + 1u) - 0.5f) * 0.0042f
                       + (vnoise(u * 210.f + 3.3f * j, v * 210.f, seed + 6u) - 0.5f) * 0.0011f;
        Hit h;
        if (log_hit(LG + 8 * j, o, f3(u + wx, v + wy, -1.f), &h, best.t)) { best = h; who = j; }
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
            const float t = (-b - sqrtf(disc)) / a;
            if (t > 1e-4f && t < best.t) {
                best.t = t; who = -1; coal = c;
                cn = norm3(f3((oc.x + t * dd.x) * ix, (oc.y + t * dd.y) * iy, oc.z + t * dd.z));
            }
        }
    }
    float3 P, n, alb;
    float code = 0.f, su = 0.f, sv = 0.f, ao = 1.f, d4[4] = {0.f, 0.f, 0.f, 0.f};
    //@fp pieces
    if (coal >= 0) {
        const float* Cc = CO + 8 * coal;
        P = add3(o, mul3(d, best.t)); n = cn;
        const float hid = hash1((unsigned)coal, seed + 120u);
        float f1, f2, id, ox, oy;                                   // its faces: blocks, with darker seams
        voro(atan2f(n.z, n.x) * 2.3f + 9.f * coal, n.y * 3.3f, seed + 121u + coal, &f1, &f2, &id, &ox, &oy);
        const float seam = 1.f - smooth(0.f, 0.14f, f2 - f1);
        const float blot = fbm(P.x * 75.f + 5.f * hid, P.y * 75.f + P.z * 60.f, seed + 122u);
        const float gap = fminf(fmaxf(pile_sdf(LG, nl, add3(P, mul3(n, 0.03f)), -1) / 0.05f, 0.f), 1.f);
        ao = (0.4f + 0.6f * gap) * (0.6f + 0.4f * smooth(-0.7f, 0.3f, n.y));
        alb = mul3(f3(0.03f, 0.027f, 0.025f), (0.5f + id) * ao);
        code = -1.f; su = Cc[0]; sv = Cc[2];
        // it glows in its cracks, and on its faces less where they look up into the open air (those cool, and ash over)
        const float top = smooth(0.1f, 0.95f, n.y) * gap;
        d4[0] = fminf(0.85f * seam + (0.12f + 0.88f * smooth(0.3f, 0.65f, blot)) * (1.f - 0.8f * top), 1.f);
        d4[1] = 0.39f + 0.6f * hid; d4[2] = 1.f;
        d4[3] = fminf(fmaxf(0.35f + 0.4f * hid + 0.5f * seam - 0.35f * top, 0.f), 1.f);
        {                                                           // broken faces, not a ball
            const float3 t1 = norm3(f3(-n.z, 0.f, n.x + 1e-4f));
            const float3 t2 = f3(n.y * t1.z - n.z * t1.y, n.z * t1.x - n.x * t1.z, n.x * t1.y - n.y * t1.x);
            n = norm3(f3(n.x - 0.5f * (ox * t1.x + oy * t2.x), n.y - 0.5f * (ox * t1.y + oy * t2.y), n.z - 0.5f * (ox * t1.z + oy * t2.z)));
        }
        d4[3] = fminf(fmaxf(0.2f + 0.6f * hid + 0.5f * (blot - 0.5f) + 0.3f * (0.5f - id), 0.f), 1.f);
    } else if (who >= 0) {
        const float* G = LG + 8 * who;
        const float3 w = f3(G[3], G[4], G[5]);
        const float r = G[7];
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
            const float tu = best.s * 46.f + 7.3f * who, tv = phi * r * 72.f;
            float f1, f2, id, ox, oy;
            voro(tu, tv, seed + 60u + who, &f1, &f2, &id, &ox, &oy);
            const float crack = 1.f - smooth(0.f, 0.075f, f2 - f1);
            const float bk = fbm(best.s * 22.f, phi * r * 190.f + who, seed + 70u);
            const float ridge = 1.f - fabsf(2.f * fbm(best.s * 9.f, phi * r * 260.f, seed + 71u) - 1.f);
            const float3 bark = mul3(f3(0.105f, 0.072f, 0.048f), 0.35f + 0.9f * bk * (0.4f + 0.6f * ridge));
            alb = bark;                                            // (the char, the ash and the glow: lf_comp, live)
            d4[0] = crack; d4[1] = id;
            d4[2] = smooth(0.42f, 0.74f, fbm(best.s * 38.f + 7.f, phi * r * 38.f, seed + 72u)) * (0.4f + 0.6f * smooth(-0.2f, 0.7f, n.y));
            d4[3] = smooth(0.4f, 0.74f, fbm(best.s * 11.f + 3.1f * who, phi * r * 11.f, seed + 73u));
            const float3 ts = w, tp = cross3(w, n);                // char blocks bulge; bark is rough
            const float bump = smooth(0.25f, 0.6f, bn) * 0.9f * smooth(0.05f, 0.5f, f1);
            n = norm3(add3(n, add3(mul3(ts, -bump * ox), mul3(tp, -bump * oy))));
            n = norm3(add3(n, mul3(tp, (1.f - bn) * 0.5f * (ridge - 0.5f))));
        } else {                                                   // end grain
            const float3 rel = sub3(P, add3(f3(G[0], G[1], G[2]), mul3(w, best.s)));
            const float3 e1 = norm3(cross3(w, f3(0.f, 1.f, 0.f))), e2 = cross3(e1, w);
            const float a = dot3(rel, e1) / r, b = dot3(rel, e2) / r;
            const float ring = 0.5f + 0.5f * sinf(best.rho * r * 1700.f + 5.f * fbm(a * 3.f, b * 3.f, seed + 80u + who));
            const float ray_ = smooth(0.78f, 0.98f, fabsf(sinf(atan2f(b, a) * 3.f + 4.f * fbm(a * 2.f, b * 2.f, seed + 81u))));
            const float3 wood = mul3(f3(0.34f, 0.235f, 0.13f), (0.72f + 0.28f * ring) * (1.f - 0.6f * ray_ * smooth(0.15f, 0.5f, best.rho)));
            float f1, f2, id, ox, oy;
            voro(a * 5.f + 3.f * who, b * 5.f, seed + 82u + who, &f1, &f2, &id, &ox, &oy);
            const float crack = 1.f - smooth(0.f, 0.12f, f2 - f1);
            alb = wood;
            d4[0] = crack; d4[1] = id; d4[2] = smooth(0.86f, 0.97f, best.rho) * 0.8f; d4[3] = id > 0.6f ? smooth(0.5f, 0.1f, f1) : 0.f;
        }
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
            const float3 stone = mul3(f3(0.085f, 0.078f, 0.072f), 0.55f + 0.7f * fbm(P.x * 6.f, P.z * 6.f, seed + 94u) * (0.6f + 0.6f * m2));
            const float ashy = 1.f - smooth(0.9f, 2.1f, sqrtf(ex * ex + ez * ez) + 0.6f * (m1 - 0.5f));
            alb = mix3(stone, ash, ashy);                          // (the char lumps and their glow: lf_comp, live)
            const float gap = fminf(fmaxf(pile_sdf(LG, nl, add3(P, f3(0.f, 0.03f, 0.f)), -1) / 0.06f, 0.f), 1.f);
            const float blot = smooth(0.38f, 0.62f, fbm(P.x * 150.f, P.z * 150.f, seed + 98u));
            code = -1.f; su = P.x; sv = P.z; ao = 0.3f + 0.7f * gap;
            d4[0] = (id > 0.42f ? 1.f : 0.f) * smooth(0.f, 0.05f, f2 - f1) * (0.25f + 0.75f * blot) * (0.5f + 0.5f * smooth(0.3f, 0.02f, f2 - f1));
            d4[1] = id; d4[2] = smooth(0.02f, 0.16f, f2 - f1); d4[3] = 0.15f + 0.85f * blot * smooth(0.35f, 0.03f, f2 - f1);
            n = norm3(f3(-1.6f * ox * lump, 1.f, -1.6f * oy * lump));
            alb = mul3(alb, ao);
        } else {                                                   // the fireback: sooty brick
            P = add3(o, mul3(d, tw));
            const float row = floorf(P.y / 0.075f);
            const float bxv = (P.x + (((int)row) & 1) * 0.1125f) / 0.225f, byv = P.y / 0.075f;
            const float fxv = bxv - floorf(bxv), fyv = byv - floorf(byv);
            const float edge = fminf(fminf(fxv, 1.f - fxv) * 0.225f, fminf(fyv, 1.f - fyv) * 0.075f);
            const float mortar = 1.f - smooth(0.004f, 0.008f, edge + 0.002f * (fbm(P.x * 60.f, P.y * 60.f, seed + 100u) - 0.5f));
            const float idb = hash1((int)floorf(bxv), (int)row, seed + 101u);
            const float tex = fbm(P.x * 40.f, P.y * 40.f, seed + 102u);
            const float3 brick = mul3(f3(0.060f, 0.034f, 0.025f), (0.7f + 0.45f * idb) * (0.6f + 0.7f * tex));
            alb = mix3(brick, mul3(f3(0.052f, 0.047f, 0.043f), 0.6f + 0.6f * tex), 0.8f * mortar);
            const float sx = P.x / 0.5f, sy = (P.y - 0.05f) / 0.75f;
            const float soot = smooth(1.15f, 0.25f, sqrtf(sx * sx + sy * sy) + 0.4f * (fbm(P.x * 5.f, P.y * 5.f, seed + 103u) - 0.5f));
            alb = mul3(alb, 1.f - 0.93f * soot);
            n = norm3(f3((fxv < 0.5f ? 1.f : -1.f) * 0.5f * mortar, (fyv < 0.5f ? 1.f : -1.f) * 0.5f * mortar, 1.f));
            alb = mul3(alb, 0.55f + 0.45f * smooth(0.0f, 0.12f, P.y));
        }
        //@fp place end
    }
    // the fire's light: inverse square, cosine, shadowed by the logs; three places, then the ember bed
    float G4[4] = {0.f, 0.f, 0.f, 0.f};
    const float3 Ps = add3(P, mul3(n, 0.004f));
    for (int k = 0; k < 15; ++k) {
        const float3 Lp = f3(LT[3 * k], LT[3 * k + 1], LT[3 * k + 2]);
        const float3 dl = sub3(Lp, Ps);
        const float r2 = dot3(dl, dl);
        const float cs = dot3(n, dl) * rsqrtf(r2 + 1e-9f);
        float e = fmaxf((cs + 0.2f) / 1.2f, 0.f) * 0.0625f / (r2 + 0.0045f);
        if (e > 1e-4f && k < 12) {
            for (int j = 0; j < nl; ++j) { Hit h; if (LG[8 * j + 7] > 0.f && log_hit(LG + 8 * j, Ps, dl, &h, 1.f)) { e *= 0.12f; break; } }
        }
        e = fminf(e, 1.6f);
        //@fp light
        if (k < 12) G4[k / 4] += 0.25f * e; else G4[3] += e * (1.f / 3.f);
    }
    //@fp room
    out->alb = alb; out->z = P.z; out->code = code; out->su = su; out->sv = sv; out->ao = ao;
    out->d4[0] = d4[0]; out->d4[1] = d4[1]; out->d4[2] = d4[2]; out->d4[3] = d4[3];
    out->G4[0] = G4[0]; out->G4[1] = G4[1]; out->G4[2] = G4[2]; out->G4[3] = G4[3];
}
// four samples a pixel: g0 = albedo as it would be unburnt, and how much of the pixel is the surface g3 names;
// g1 = light from the three places and the embers; g2 = the samples' depths (which slices show in front of the surface);
// g3 = which surface (Surf.code), where on its fuel map, its shading by what is near; g4 = Surf.d4.
// Traced a band of rows at a time (Y0 on): the logs burn down and settle, and the picture is re-traced behind.
extern "C" __global__
void lf_gbuf(float4* __restrict__ g0, float4* __restrict__ g1, float4* __restrict__ g2, const int W, const int H,
             const float* __restrict__ LG, const int nl, const float* __restrict__ CP, const float* __restrict__ LT,
             float4* __restrict__ g3, float4* __restrict__ g4, const float4* __restrict__ FA, const int Y0,
             const float* __restrict__ CO, const int nco, const int ns, const int X0)
{
    const int x = X0 + blockIdx.x * blockDim.x + threadIdx.x, y = Y0 + blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float sx[4] = {0.375f, 0.875f, 0.125f, 0.625f}, sy[4] = {0.125f, 0.375f, 0.625f, 0.875f};
    float4 a = make_float4(0.f, 0.f, 0.f, 0.f), b = a;
    Surf s[4];
    const float inv = 1.f / ns;                                   // (ns = 1: a quick trace, while something falls)
    for (int k = 0; k < ns; ++k) {
        const float px = ns == 1 ? 0.5f : sx[k], py = ns == 1 ? 0.5f : sy[k];
        const float u = ((x + px) / W * 2.f - 1.f) * CP[3] * CP[4], v = (1.f - (y + py) / H * 2.f) * CP[3] + CP[5];
        pile_sample(u, v, LG, nl, CP, LT, FA, CO, nco, &s[k]);
        a.x += s[k].alb.x; a.y += s[k].alb.y; a.z += s[k].alb.z;
        b.x += s[k].G4[0]; b.y += s[k].G4[1]; b.z += s[k].G4[2]; b.w += s[k].G4[3];
    }
    int bk = 0, bc = 0;                                           // the surface most of the pixel is
    for (int k = 0; k < ns; ++k) {
        int c = 0;
        for (int m = 0; m < ns; ++m) c += (floorf(s[m].code) == floorf(s[k].code)) ? 1 : 0;
        if (c > bc) { bc = c; bk = k; }
    }
    g0[y * W + x] = make_float4(inv * a.x, inv * a.y, inv * a.z, inv * bc);
    g1[y * W + x] = make_float4(inv * b.x, inv * b.y, inv * b.z, inv * b.w);
    g2[y * W + x] = make_float4(s[0].z, s[1 % ns].z, s[2 % ns].z, s[3 % ns].z);    // (lf_comp: slice_vis)
    g3[y * W + x] = make_float4(s[bk].code, s[bk].su, s[bk].sv, s[bk].ao);
    g4[y * W + x] = make_float4(s[bk].d4[0], s[bk].d4[1], s[bk].d4[2], s[bk].d4[3]);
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
extern "C" __global__
void lf_comp(const float4* __restrict__ g0, const float4* __restrict__ g1, const float4* __restrict__ g2,
             const float4* __restrict__ E, const float4* __restrict__ b0, const float4* __restrict__ b1,
             const float4* __restrict__ phi, const float* __restrict__ L, uchar4* __restrict__ out,
             const int W, const int H, const int w0, const int h0, const int w1, const int h1,
             const float* __restrict__ P, const float2* __restrict__ M, const float4* __restrict__ g3,
             const float4* __restrict__ g4, const float4* __restrict__ FA, const float4* __restrict__ FB,
             const float4* __restrict__ bed)
{
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float X = (x + 0.5f) / W, Y = (y + 0.5f) / H;
    // heat haze: what is behind the plume shifts with the gradient of the heat in front of it
    const float hz = P[P_HAZE];
    float4 A = g0[y * W + x], B = g1[y * W + x];
    const float4 gv = g2[y * W + x];
    int kx = x, ky = y;                                          // where the surface's own record is read
    if (hz > 0.f) {
        const float e = 1.2f;
        const float gx = bil4(b1, X * w1 + e, Y * h1, w1, h1).w - bil4(b1, X * w1 - e, Y * h1, w1, h1).w;
        const float gy = bil4(b1, X * w1, Y * h1 + e, w1, h1).w - bil4(b1, X * w1, Y * h1 - e, w1, h1).w;
        float ox = hz * gx * H, oy = hz * gy * H;
        const float om = ox * ox + oy * oy;
        if (om > 4.f) { const float k = 2.f * rsqrtf(om); ox *= k; oy *= k; }
        if (om > 4e-4f) {
            A = bil4(g0, x + 0.5f + ox, y + 0.5f + oy, W, H);
            B = bil4(g1, x + 0.5f + ox, y + 0.5f + oy, W, H);
            kx = min(max((int)(x + 0.5f + ox), 0), W - 1); ky = min(max((int)(y + 0.5f + oy), 0), H - 1);
        }
    }
    const float4 p0 = phi[0], p1 = phi[1], p2 = phi[2];
    const float lg = P[P_LIGHT];
    float3 lit = make_float3(lg * (B.x * p0.x + B.y * p1.x + B.z * p2.x) + P[P_AMB],
                             lg * (B.x * p0.y + B.y * p1.y + B.z * p2.y) + P[P_AMB],
                             lg * (B.x * p0.z + B.y * p1.z + B.z * p2.z) + P[P_AMB]);
    // The wood as the fuel has it now: bark blackens as it chars, the char cracks into blocks, glows in the
    // cracks while the wood under it still gives off gas, glows on its faces where the char itself is burning
    // (by its own heat: more where the air reaches it), and greys over with ash; the bed likewise.
    const float fire = fminf((p0.x + p1.x + p2.x) * 0.25f, 1.5f);
    const float4 K3 = g3[ky * W + kx], K4 = g4[ky * W + kx];
    float emb = 0.f, Tem = P[P_EMBT];
    if (K3.x >= 0.5f) {
        const int j = min((int)K3.x - 1, MAX_LOGS - 1);
        const bool cap = K3.x - floorf(K3.x) > 0.25f;
        const float4 sa = fsamp(FA, j, K3.y, K3.z), sb = fsamp(FB, j, K3.y, K3.z);
        const float gone = smooth(0.12f, 0.02f, sa.y) * smooth(0.05f, 0.01f, sa.z);     // no wood, no char: ash
        const float scorch = fmaxf(fmaxf(smooth(0.f, 0.035f, sa.z), cap ? K4.z : 0.f), gone);
        const float crk = smooth(0.03f, 0.14f, sa.z);
        const float sh = (cap ? 0.03f * (0.5f + 0.8f * K4.y) * (1.f - 0.7f * K4.x)
                              : 0.024f * (0.45f + 0.9f * K4.y) * (1.f - 0.75f * K4.x * crk)) * K3.w;
        const float k1 = A.w * scorch;
        A.x += (sh - A.x) * k1; A.y += (0.88f * sh - A.y) * k1; A.z += (0.84f * sh - A.z) * k1;
        const float ashm = fminf((cap ? 0.3f : K4.z) * smooth(0.04f, 0.6f, sb.z) + gone, 1.f);
        const float k2 = A.w * 0.8f * ashm * (0.6f + 0.4f * K4.y), av = 0.40f * K3.w;
        A.x += (av - A.x) * k2; A.y += (0.95f * av - A.y) * k2; A.z += (0.875f * av - A.z) * k2;
        // char glows by its own heat (the ramp makes 1000 K dull and 1300 K bright): its faces where ash has not
        // greyed them, and its cracks, which look into the hotter wood under it
        const float hot = smooth(0.2f, 0.42f, sa.x);
        const float e_face = scorch * smooth(0.3f, 0.46f, sa.x) * (1.f - 0.9f * ashm) * (0.3f + 0.7f * K4.w) * (1.f - 0.5f * K4.x)
                           * (0.55f + 0.45f * fminf(2.f * sb.y, 1.f));
        const float e_crk = K4.x * crk * hot * (0.3f + 0.7f * fminf(sb.x, 1.f));
        emb = A.w * fminf(e_face + e_crk, 1.f);
        Tem = fminf(fmaxf(0.50f + 0.16f * smooth(0.3f, 0.9f, sa.x) + 0.12f * (K4.w - 0.5f) + 0.08f * K4.x * crk + 0.03f * fire, 0.40f), 0.75f);
    } else if (K3.x < -0.5f) {
        const float4 bs = bsamp(bed, K3.y, K3.z);
        const float lump = K4.z * smooth(0.03f, 0.35f, bs.y);
        const float k1 = A.w * lump * (K4.y > 0.38f ? 0.9f : 0.3f), sh = 0.03f * (0.5f + K4.y) * K3.w;
        A.x += (sh - A.x) * k1; A.y += (0.9f * sh - A.y) * k1; A.z += (0.83f * sh - A.z) * k1;
        const float k2 = A.w * 0.55f * smooth(0.25f, 0.95f, bs.z) * (1.f - 0.7f * lump), av = 0.32f * K3.w;
        A.x += (av - A.x) * k2; A.y += (0.95f * av - A.y) * k2; A.z += (0.88f * av - A.z) * k2;
        emb = A.w * K4.x * smooth(0.3f, 0.46f, bs.x + 0.25f * (K4.y - 0.7f)) * (0.5f + 0.5f * fminf(1.6f * bs.w, 1.f)) * smooth(0.02f, 0.2f, bs.y);
        Tem = fminf(fmaxf(0.50f + 0.16f * smooth(0.3f, 0.9f, bs.x) + 0.16f * (K4.w - 0.5f) + 0.03f * fire, 0.40f), 0.74f);
    }
    // (Embers are solid and glow by their own heat alone, so they keep the steep brightness-for-temperature of
    // a glowing body: the flames' table is flattened for soot seen against the dark (LUT_GAMMA), and read as it
    // stands a dull ember comes out as bright as a flame.  Y^EMBX takes the table back to the 0.62 they were set at.)
    float3 ec = lut(L, Tem), el = lut(L, P[P_EMBT]);
    {
        const float ye = __powf(fmaxf(0.2126f * ec.x + 0.7152f * ec.y + 0.0722f * ec.z, 1e-6f), P[P_EMBX]);
        const float yl = __powf(fmaxf(0.2126f * el.x + 0.7152f * el.y + 0.0722f * el.z, 1e-6f), P[P_EMBX]);
        ec.x *= ye; ec.y *= ye; ec.z *= ye; el.x *= yl; el.y *= yl; el.z *= yl;
    }
    const float eg = P[P_EMBG], egl = eg * P[P_FEMB];
    lit.x += P[P_EMBL] * B.w * el.x * egl; lit.y += P[P_EMBL] * B.w * el.y * egl; lit.z += P[P_EMBL] * B.w * el.z * egl;
    float3 col = make_float3(A.x * lit.x + emb * ec.x * eg, A.y * lit.y + emb * ec.y * eg, A.z * lit.z + emb * ec.z * eg);
    // the flames: each slice where it falls on the screen, hidden by whatever is nearer than it
    #pragma unroll
    for (int l = 0; l < NL; ++l) {
        const float ex = P[P_AX0 + l] * X + P[P_BX0 + l], ey = P[P_AY0 + l] * Y + P[P_BY0 + l];
        if (ex <= 0.f || ex >= (float)EW || ey <= 0.f || ey >= (float)EH) continue;
        const float vis = slice_vis(gv, zl_of(l)) * smooth(0.f, P[P_EDGE] * EW, fminf(ex, EW - ex))
                        * smooth(0.f, 0.05f * EH, ey);
        if (vis <= 0.f) continue;
        const float4 e = bil4(E + l * EH * EW, ex, ey, EW, EH);
        // ---- smoke (begin): this slice's veil over everything behind it, back slice first.  It gives no light
        // of its own: soot takes light out (a little more of the blue, so thin it browns what is behind), and
        // droplets send on the light that falls on them - the firelight pooled round this point (the glow
        // chain's wide level) and the room's cool light.  Thin, they scatter blue; thick, yellow-grey.
        const float2 m = mbil(M, l, ex * 0.5f, ey * 0.5f);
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
                const float k = 0.5f / (1.f + (dx * dx + dy * dy) * (1.f / (0.14f * 0.14f)));
                const float4 f = phi[c];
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
    const float ex_ = P[P_EXPO];
    col.x = fmaxf(col.x, 0.f) * ex_; col.y = fmaxf(col.y, 0.f) * ex_; col.z = fmaxf(col.z, 0.f) * ex_;
    {
        const float a = P[P_INSET], sp = P[P_SHP], k = 1.f - 3.f * a, s1 = a * (col.x + col.y + col.z);
        const float r = shoulder(k * col.x + s1, sp), g = shoulder(k * col.y + s1, sp), b = shoulder(k * col.z + s1, sp);
        const float s2 = a * (r + g + b), ik = 1.f / k;
        col.x = fmaxf((r - s2) * ik, 0.f); col.y = fmaxf((g - s2) * ik, 0.f); col.z = fmaxf((b - s2) * ik, 0.f);
    }
    const float go = P[P_GAINOUT];
    col.x = fminf(col.x * go, 1.f); col.y = fminf(col.y * go, 1.f); col.z = fminf(col.z * go, 1.f);
    col.x = col.x <= 0.0031308f ? 12.92f * col.x : 1.055f * __powf(col.x, 0.41667f) - 0.055f;
    col.y = col.y <= 0.0031308f ? 12.92f * col.y : 1.055f * __powf(col.y, 0.41667f) - 0.055f;
    col.z = col.z <= 0.0031308f ? 12.92f * col.z : 1.055f * __powf(col.z, 0.41667f) - 0.055f;
    const float dth = hash1(x, y, 5u) + hash1(x, y, 9u) - 1.f;      // a fixed dither: no bands in the dark glow
    out[y * W + x] = pack(make_float4(255.f * col.x + dth, 255.f * col.y + dth, 255.f * col.z + dth, 255.f));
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
            const float k = 0.045f * fminf(Bx[3], Bx[5]);
            db = f3(u + k * (fbm(u * 46.f + 5.f * b, v * 46.f, seed + 400u) - 0.5f), v + k * (fbm(u * 46.f, v * 46.f + 7.f * b, seed + 401u) - 0.5f), -1.f);
        }
        if (fp_piece_hit(Bx, o, db, best.t, &tt, &nn)) {
            // (what of it is under the ground there is not seen: a stone half sunk, a bar lying in the ash)
            const float hx = o.x + db.x * tt, hy = o.y + db.y * tt, hz = o.z - tt;
            const float gy = FP[FP_FY] > -1e-4f || (fabsf(hx) < FP[FP_BEDW] && hz > FP[FP_BEDZ0] && hz < FP[FP_BEDZ1]) ? 0.f : FP[FP_FY];
            if (hy > gy - 1e-4f) { best.t = tt; piece = b; pn = nn; }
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
        fp_matl((int)Bx[6], (lump ? P.x + 0.6f * P.y : dot3(P, ta)) + 3.f * var, lump ? P.z + 0.5f * P.y : dot3(P, tb), ta, tb, var, FP, seed, &alb, &n, &gloss);
        ao = 0.45f + 0.55f * fminf(fmaxf(pile_sdf(LG, nl, add3(P, mul3(pn, 0.03f)), -1) / 0.05f, 0.f), 1.f);
        if ((int)Bx[6] == 8) {                                      // a stone by a fire: sooted on the side that faces it
            const float3 tf = norm3(f3(-P.x, 0.25f - P.y, -P.z));
            ao *= 1.f - 0.25f * smooth(0.f, 0.8f, dot3(pn, tf)) * (0.6f + 0.4f * var);
        }
        else {                                                      // iron in the fire's reach: sooted, its polish gone
            const float3 df = f3(P.x * 0.6f, P.y - 0.12f, P.z);
            const float st = smooth(0.34f, 0.14f, sqrtf(dot3(df, df)));
            ao *= 1.f - 0.6f * st; gloss *= 1.f - st;
        }
        alb = mul3(alb, ao * occ);
    } else
""",
    # what is behind everything: the place, not the brick hearth (whose code, between these two, is never reached)
    "//@fp place end": "}",
    "//@fp place": "fp_place(o, d, FP, seed, LG, nl, &P, &n, &alb, &code, &su, &sv, &ao, d4, &gloss); if (false) {",
    # each light: the place's own shadows, and a polished surface's shine (iron, glaze, marble)
    "//@fp light": r"""
        if (e > 1e-4f || gloss > 0.f) {
            if (gloss > 0.f && k < 12 && cs > 0.f) {
                const float3 hv = norm3(add3(mul3(dl, rsqrtf(r2 + 1e-9f)), norm3(sub3(o, Ps))));
                const float nh = fmaxf(dot3(n, hv), 0.f), n2 = nh * nh, n8 = n2 * n2 * n2 * n2;
                e += fminf(gloss * 0.05f * n8 * n8 * n8 * 0.0625f / (r2 + 0.0045f)
                           / fmaxf(0.2126f * alb.x + 0.7152f * alb.y + 0.0722f * alb.z, 0.01f), 6.f);
            }
            e *= fp_shadow(FP, Ps, Lp);
        }
""",
    # the room gives a little of the fire's light back, from in front
    "//@fp room": r"""
    {
        const float rb = FP[FP_BOUNCE] * (0.3f + 0.7f * fmaxf(n.z, 0.f));
        G4[0] += rb; G4[1] += rb; G4[2] += rb;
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
                    for (int b = (int)FP[FP_NIN], nb = (int)FP[FP_NBOX]; b < nb; ++b) {
                        float tt; float3 nn;
                        if (fp_piece_hit(FP + FP_BOX + 8 * b, Ps, dl, 1.f, &tt, &nn)) { e *= 0.08f; break; }
                    }
                    G4[0] += V[3] * e; G4[1] += V[4] * e; G4[2] += V[5] * e;
                }
            }
        }
    }
""",
}


def _styled_prepass(src: str) -> str:
    seg = src[src.index("//@fp copy begin"):src.index("//@fp copy end")]
    seg = seg.replace("pile_sample", "pile_sample_fp").replace("lf_gbuf", "lf_gbuf_fp")
    for mark, code in _FP_HOOKS.items():
        assert seg.count(mark) == 1, mark
        seg = seg.replace(mark, code)
    return seg


_SRC += _styled_prepass(_SRC)

_KERNELS = ("lf_vel", "lf_conf", "lf_div", "lf_jacobi", "lf_jacobik", "lf_proj", "lf_sca", "lf_scb", "lf_emit", "lf_sparks",
            "lf_pre", "lf_chain", "lf_gbuf", "lf_comp", "lf_shut", "lf_smoke", "lf_smup", "lf_fuel", "lf_bed",
            "lf_fsum", "lf_src")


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
#   foot     the bed of embers' half width and half depth
#   air      what the place does to the air: (x, +) on the draught setting; the flue's draw, m/s
#   room     how much of the fire's light the room gives back (bounce); x its own dim light (light); the hearth
#            and floor in front giving the fire's light back up onto the surround (hearth_bounce: x the one
#            bounce off them as it is worked out from where they lie)
# Real sizes (looked up 21 Dec): a Victorian tiled register grate is a 38 x 38 in cast insert about 13 in deep with
# a 16 in fire, its tile panels five 6 in tiles high; Georgian marble chimneypieces have openings about 40 in wide
# by 36-40 in high, their dog grates about 25-30 in wide, 15 in deep and 16-24 in high; Gothic fire-dogs stand
# 15-29 in high and run 27 in back; a great hall's hearth is two to three metres wide.
MATS = {"brick": 0, "ashlar": 1, "firebrick": 2, "cast_iron": 3, "tile": 4, "marble": 5, "flagstone": 6, "earth": 7,
        "fieldstone": 8, "steel": 9, "brass": 10, "plaster": 11, "slate": 12, "quarry_tile": 13, "wrought_iron": 14,
        "painted_wood": 15, "siena": 16}
DEFAULT_STYLE = "hearth"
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
    },
    # A great hall's hearth: dressed stone, two metres wide and 0.9 m deep, splayed cheeks, a flagged floor, a
    # pair of wrought-iron fire-dogs.  A great back log, a middle log and a forestick across the dogs' bars, two
    # more in the valleys between them.  The bars lie in the ash, just proud of it: big logs held 4-7 cm clear of
    # the embers were tried (21 Dec) and burnt down to a quarter to a half of their first flames in half an hour,
    # where the brick hearth's pile keeps over half; the fuel model wants its logs in the embers.
    "great_hall": {
        "label": "Great hall",
        "view": {"cam": (0.0, 0.80, 3.4), "height": 1.15, "floor_at": 0.20},
        "back": {"z": -0.50, "half_width": 0.83, "of": "ashlar", "soot": 1.0, "soot_reach": 2.3},
        "front": {"z": 0.40, "half_width": 1.0, "height": 1.5, "arch": 0.22, "of": "ashlar", "band": 0.5, "wall": "ashlar"},
        "cheeks": ("ashlar", "ashlar"),
        "floor": "flagstone", "hearth": "flagstone",
        "dogs": {"x": 0.27, "top": 0.12, "bar": 0.034, "back": -0.47, "front": 0.26, "upright": 0.62, "spread": 0.10,
                 "foot": 0.12, "knob": 0.034, "of": "wrought_iron"},
        "logs": [
            ((0.0, 0.02), 0.09, (-0.150, 0.004), ("yaw", 2, 2, 0.0), (0.43, 0.02), 0.076),
            ((0.04, 0.02), 0.07, (0.005, 0.004), ("yaw", -3, 2, 0.0), (0.38, 0.02), 0.064),
            ((-0.05, 0.02), 0.07, (0.140, 0.004), ("yaw", 3, 2, 0.0), (0.33, 0.02), 0.054),
            ((0.03, 0.03), 0.25, (-0.070, 0.006), ("yaw", -6, 3, 0.0), (0.36, 0.02), 0.058),
            ((-0.06, 0.03), 0.22, (0.075, 0.006), ("yaw", 8, 3, 0.0), (0.29, 0.02), 0.047),
        ],
        "mirror": True,
        "new_log": {"length": (0.62, 0.76), "radius": (0.050, 0.062)},
        "foot": (0.36, 0.22),
        "air": {"draught": (1.0, 0.05), "flue": 0.45},
        "room": {"bounce": 0.004},
    },
    # A cosy Victorian parlour's: a 38 in cast-iron tiled register grate.  The fire is 16 in wide in a firebrick
    # box behind three bars, 6 in off the hearth over an ash-pan cover; a canopy over it; a panel of five pressed
    # 6 in tiles splayed each side; a quarry-tiled hearth; a painted mantel's jambs.  Small split logs.
    "victorian": {
        "label": "Victorian grate",
        "view": {"cam": (0.0, 0.50, 2.2), "height": 0.95, "floor_at": 0.38},
        "drop": 0.16,
        "back": {"z": -0.15, "half_width": 0.20, "of": "firebrick", "soot": 1.04, "soot_reach": 1.3},
        "plate": {"z": 0.17, "half_width": 0.20, "height": 0.40, "arch": 0.06, "of": "cast_iron"},
        "front": {"z": 0.27, "half_width": 0.315, "height": 0.60, "of": "cast_iron", "band": 0.17,
                  "surround": "painted_wood", "band2": 0.17, "wall": "plaster"},
        "cheeks": ("firebrick", "tile"),
        "tile": (0.26, 0.04, 0.03),
        "floor": "cast_iron", "hearth": "quarry_tile",
        "grate": {"half_width": 0.20, "back": -0.15, "front": 0.178, "bar": 0.008, "bars": (0.030, 0.078, 0.126),
                  "grid": {"pitch": 0.022, "bar": 0.010, "depth": 0.014},
                  "fret": {"pitch": 28, "slot": 12}, "of": "cast_iron"},
        "logs": [
            ((0.0, 0.006), 0.038, (-0.100, 0.003), ("yaw", 1, 1.5, 0.0), (0.160, 0.008), 0.038),
            ((0.008, 0.006), 0.036, (-0.020, 0.003), ("yaw", -1.5, 1.5, 0.0), (0.150, 0.008), 0.036),
            ((-0.008, 0.006), 0.034, (0.096, 0.003), ("yaw", 1, 1.5, 0.0), (0.155, 0.008), 0.034),
            ((0.01, 0.008), 0.11, (-0.060, 0.004), ("yaw", -3, 2.5, 0.0), (0.140, 0.008), 0.032),
            ((-0.015, 0.008), 0.10, (0.040, 0.004), ("yaw", 5, 3, 0.0), (0.125, 0.008), 0.029),
        ],
        "mirror": True,
        "new_log": {"length": (0.24, 0.30), "radius": (0.028, 0.036)},
        "foot": (0.24, 0.19),
        "air": {"draught": (0.6, 0.0), "flue": 0.40},
        "room": {"bounce": 0.006},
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
        "view": {"cam": (0.0, 0.50, 4.6), "height": 1.62, "floor_at": 0.36},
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
        "room": {"bounce": 0.003, "hearth_bounce": 30.0},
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
        "new_log": {"length": (0.36, 0.46), "radius": (0.040, 0.052)},
        "foot": (0.34, 0.22),
        "air": {"draught": (1.0, 0.20), "flue": 0.0},
        "room": {"bounce": 0.0},
    },
}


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
    return out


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
    pieces += [_piece(*p) for p in st.get("pieces", ())]
    nin = len(pieces)                                    # (the rest stand before the wall: see the pieces' hook)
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
    F["TINT"], F["TINT_G"], F["TINT_B"] = st.get("tile", (0.2, 0.2, 0.2))
    F["BOUNCE"] = st.get("room", {}).get("bounce", 0.0)
    F["NBOX"], F["NIN"] = len(pieces), nin
    if cpc:
        F["CARVED"], F["ZF"] = 1.0, front["z"] + cpc["shelf"]["depth"]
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
    air = st.get("air", {})
    return {"name": name, "kind": kind, "cam": tuple(st["view"]["cam"]), "view_h": st["view"]["height"],
            "floor_at": st["view"]["floor_at"], "block": block, "pile_back": pile_back,
            "planes": planes, "foot": tuple(st["foot"]), "new_log": st["new_log"],
            "bed": (grate["half_width"], grate["back"], grate["front"]) if grate else None, "across": bool(dogs),
            "draught": tuple(air.get("draught", (1.0, 0.0))),
            "tune": {"SMOKE_FLUE": float(air["flue"])} if "flue" in air else {},
            "lift": 0.09 if drop > 0 else 0.0,           # (see fp_lights)
            "light": float(st.get("room", {}).get("light", 1.0))}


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
        c[2] = float(np.clip(c[2], 0.0, max(ZL)))        # and on the fire's near side (on the far side it rolls off behind)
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
    radius.  The seed moves them a little and may mirror the pile."""
    st = FIREPLACES[style]
    rng = np.random.default_rng(seed)
    j = lambda s: float(rng.uniform(-s, s)) if s else 0.0  # noqa: E731

    def yaw(deg, pitch=0.0):
        a, b = math.radians(deg), math.radians(pitch)
        return (math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b))

    logs = []   # centre, axis, half length, radius
    for (x, jx), y, (z, jz), way, (hl, jh), r in st["logs"]:
        c = (x + j(jx), y, z + j(jz))
        w = yaw(way[1] + j(way[2]), way[3]) if way[0] == "yaw" else _unit(way[1])
        logs.append((c, w, hl + j(jh), r))
    mirror = -1.0 if st.get("mirror") and rng.uniform() < 0.5 else 1.0
    out = np.zeros((len(logs), 8), np.float32)
    for i, (c, w, hl, r) in enumerate(logs):
        c, w = np.array(c, np.float64), _unit(w)
        c[0] *= mirror
        w[0] *= mirror
        out[i, 0:3] = c - w * hl
        out[i, 3:6] = w
        out[i, 6] = 2.0 * hl
        out[i, 7] = r
    return out
# ------------------------------------------------------------------ the fireplace (style): end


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
    left = (0.72, 0.78, 0.90, 0.86, 0.97, 1.0)
    A = np.zeros((MAX_LOGS, NV, NU, 4), np.float32)
    B = np.zeros_like(A)
    C = np.zeros_like(A)
    C[..., 3] = 1.0
    LX = np.zeros((MAX_LOGS, 4), np.float32)
    for j in range(MAX_LOGS):
        G = logs[j]
        if G[7] <= 0:
            continue
        pts, n = _patch_points(G)
        nz = np.kron(rng.uniform(size=(NV // 4, NU // 4)), np.ones((4, 4)))
        nz = (nz + np.roll(nz, 2, 0) + np.roll(nz, 2, 1) + np.roll(nz, (2, 2), (0, 1))) * 0.25
        bf = np.clip(1.0 - _sstep(0.17, 0.42, np.hypot(pts[..., 0], 1.25 * pts[..., 2])) + 0.3 * (nz - 0.5), 0.0, 1.0)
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


class LogFire(Source):
    name = "log_fire"
    label = "Log fire"
    description = "A hearth fire: simulated flames over a pile of logs, with embers, sparks and its own light."
    params = {
        "style": _enum(tuple(FIREPLACES), DEFAULT_STYLE, "Fireplace"),
        "fire_size": num(0.0, 1.0, 0.5, "Fire size", tier="regional", basic=True),
        "draught": num(0.0, 1.0, 0.15, "Draught", tier="regional"),
        "crackle": num(0.0, 1.0, 0.4, "Sparks", tier="regional", basic=True),
        "embers": num(0.0, 1.0, 0.6, "Ember glow", tier="regional"),
        "warmth": num(0.0, 1.0, 0.5, "Warmth", tier="regional"),
        "exposure": num(0.2, 3.0, 1.0, "Exposure", tier="regional"),
        "bloom": num(0.0, 1.0, 0.5, "Glow", tier="regional"),
        "haze": num(0.0, 1.0, 0.5, "Heat haze", tier="regional"),
        "surround": num(0.0, 1.0, 0.6, "Hearth light", tier="regional"),
        **{k: num(lo, hi, TUNE[c], label, tier="regional") for k, (c, lo, hi, label) in KNOBS.items()},
        "burn_speed": num(0.0, 240.0, 1.0, "Burn speed (1 = real time)", step=0.5, tier="regional"),
        "add_log": _flag(False, "Put a log on"),
        **standard_scene_params(palette=None, render_scale=0.5),
    }

    for _n in KNOBS:
        params[_n]["x-ui"]["group"] = "Calibration/Other"
    for _g, _names in GROUPS.items():
        for _n in _names:
            if _n in params:
                params[_n]["x-ui"]["group"] = _g

    # ------------------------------------------------------------------ setup
    def setup(self, ctx, params: dict) -> None:
        super().setup(ctx, params)
        cp = ctx.cp
        f32 = cp.float32
        self.w, self.h = internal_size(ctx, float(params["render_scale"]))
        w, h = self.w, self.h
        seed = int(params["seed"])
        screen = getattr(ctx, "screen", None)
        if screen:                                   # two TVs in one room: each its own pile and its own flames
            seed = (seed + zlib.crc32(str(screen).encode())) % (1 << 30)
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        fp = self.fp = fireplace(params.get("style", DEFAULT_STYLE))     # the fireplace (style): the place, its framing
        CAM, VIEW_H, FLOOR_AT = fp["cam"], fp["view_h"], fp["floor_at"]  # (its own, from here to the end of setup)
        mod = raw_module(_SRC, ("--std=c++14", "--use_fast_math"))
        self.k = {n: mod.get_function(n) for n in _KERNELS}
        if fp["kind"]:                                   # (any place but the brick hearth: its own pre-pass)
            self.k["lf_gbuf"] = mod.get_function("lf_gbuf_fp")

        self.va = cp.zeros((NL * VH, VW, 2), f32)
        self.vb = cp.zeros((NL * VH, VW, 2), f32)
        self.pa = cp.zeros((NL * VH, VW), f32)
        self.pb = cp.zeros((NL * VH, VW), f32)
        self.dv = cp.zeros((NL * VH, VW), f32)
        air = np.zeros((NL * GH, GW, 4), np.float32)
        air[..., 1] = 1.0
        self.s = [cp.asarray(air), cp.asarray(air), cp.asarray(air)]
        self.q = cp.zeros((NL * GH, GW, 2), f32)
        self.m = [cp.zeros((NL * VH, VW, 2), f32), cp.zeros((NL * VH, VW, 2), f32)]   # smoke: dark, pale
        self.mu = cp.zeros((NL * GH, GW, 2), f32)                                     # ... as drawn
        self.geo = cp.zeros((NL * GH, GW, 2), f32)
        self.gsm = cp.zeros((NL * GH, GW, 4), f32)       # smoke, steam, the surface's heat, its glow (lf_src)
        self.E = cp.zeros((NL * EH, EW, 4), f32)
        self.E0 = cp.zeros((NL * EH, EW, 4), f32)        # before the shutter
        self.g0 = cp.zeros((h, w, 4), f32)
        self.g1 = cp.zeros((h, w, 4), f32)
        self.g2 = cp.zeros((h, w, 4), f32)
        self.g3 = cp.zeros((h, w, 4), f32)
        self.g4 = cp.zeros((h, w, 4), f32)
        self.gback = [cp.zeros((h, w, 4), f32) for _ in range(5)]     # the picture's pre-pass, being re-traced
        self.buf = cp.zeros((h, w, 4), cp.uint8)
        self.mip, sz = [], []
        bw, bh = max(8, w // 4), max(8, h // 4)
        for _ in range(LEVELS):
            self.mip.append(cp.zeros((bh, bw, 4), f32))
            sz += [bw, bh]
            bw, bh = max(2, bw // 2), max(2, bh // 2)
        self.mip_sz = sz
        self.sz = cp.asarray(np.array(sz, np.int32))
        self.phi = cp.zeros((4, 4), f32)
        self.sp = cp.zeros((NSPK, 8), f32)
        self.P = cp.zeros(P_LEN, f32)
        self.Ph = np.zeros(P_LEN, np.float32)
        self.lut = cp.zeros((LUT_N, 4), f32)
        self.lut_key = None

        # the camera: a long lens from across the room, raised and shifted so the hearth floor shows
        asp = ctx.width / ctx.height
        tanh = max(0.5 * VIEW_H / CAM[2], 0.6 / CAM[2] / asp)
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
        built = build_pile(seed, fp["name"])
        if getattr(self, "pile", None) is not None:      # a change of fireplace sets up again: the old pile's process goes
            self.pile.close()
        # (in a process of its own: see logpile.py; the planes are a grate's sides and bars, the fire-dogs' height)
        self.pile = make_pile(MAX_LOGS, back_z=fp["pile_back"], planes=fp["planes"])
        for j in range(len(built)):
            self.pile.lay(j, built[j])
            self.pile.settle(6.0)
        logs = self.pile.poses().astype(np.float32)      # every slot, the empty ones with no radius
        self.logs_h = logs
        self.logs = cp.asarray(logs.reshape(-1))
        nl = np.int32(MAX_LOGS)
        m = -1.0 if logs[3, 3] < 0 else 1.0            # the leaning log's side: the fire sits a little off it
        places = [(-0.15, 0.21, 0.0), (0.0, 0.27, 0.0), (0.15, 0.21, 0.0)]
        embers = [(-0.09, 0.025, 0.0), (0.0, 0.03, 0.02), (0.09, 0.025, 0.0)]
        if fp["kind"]:                                   # (another place's pile is another shape: from the pile itself)
            places, embers = fp_lights(logs, fp)
        lights = []
        for (px, py, pz) in places:
            for _ in range(4):
                o = self.rng.normal(0.0, 0.045, 3)
                lights.append((px + o[0], max(py + o[1], 0.1), pz + o[2]))
        lights += embers
        for c, (px, py, pz) in enumerate(places):
            t = CAM[2] - pz
            Ph[P_IDX["CU0"] + 2 * c] = ((px - CAM[0]) / (t * tanh * asp) + 1.0) * 0.5
            Ph[P_IDX["CV0"] + 2 * c] = (1.0 - ((py - CAM[1]) / t - shift) / tanh) * 0.5
        self.lights = cp.asarray(np.array(lights, np.float32).reshape(-1))
        self.camp = cp.asarray(np.array([*CAM, tanh, asp, shift, float(seed % 9973), 0.0, *fp["block"]], np.float32))
        # the fuel: every log's surface map, the bed's, and the pile as it is to come to rest
        fa, fb, fc, lx, bed = first_fuel(logs, self.rng, fp["foot"])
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
        self.cur = logs.astype(np.float64)               # the pile as last handed to a trace
        self.tgt = logs.astype(np.float64)               # ... and as it is now (the rigid bodies' own poses)
        self.pending = [False] * MAX_LOGS                # a new log not yet in the picture
        self.rt = None                                   # a re-trace under way
        self.rt_fuel_t = 0.0
        self.fuel_t = 0.0                                # the fuel's clock, s
        self.wood_full = float(sum(lx[j, 0] ** 2 * logs[j, 6] for j in range(MAX_LOGS)))
        self.last_add = 0.0
        self.add_was = False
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
        self.dt_frame = None                    # the shortest frame time a render has asked for: the stream's own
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
        self._trace(self.gback, self.logs, 0, h)
        self._swap_trace(logs)
        self._find_cracks(self.logs_h[self.logs_h[:, 7] > 0])    # (at once, the first time: nothing is on screen yet)
        self.crack_job = None
        launch_2d(self.k["lf_src"], GW, GH * NL, (self.geo, self.gsm, self.logs, self.fA, self.fB, self.fC, self.bed, self.P))
        self._mirror = m

        # slow state
        self.t = float(self.rng.uniform(0.0, 600.0))
        self.frame = 0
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

    def close(self) -> None:
        if getattr(self, "pile", None) is not None:
            self.pile.close()                            # (its process ends with it)
            self.pile = None
        self.va = self.vb = self.pa = self.pb = self.dv = self.s = self.q = self.geo = self.E = self.E0 = self.m = self.mu = None
        self.g0 = self.g1 = self.g2 = self.buf = self.mip = None
        self.g3 = self.g4 = self.gback = self.gsm = self.fA = self.fA1 = self.fB = self.fC = self.bed = self.bed1 = None

    # ------------------------------------------------------------------ helpers
    def _crack_slice(self, logs: np.ndarray, l: int, step: int) -> list:
        """One slice's crack places (see _find_cracks), looked for every `step` cells."""
        xs = X0 + (np.arange(0, GW, step) + 0.5) / GW * DOM_W
        ys = (1.0 - (np.arange(0, GH, step) + 0.5) / GH) * DOM_H
        gx, gy = np.meshgrid(xs, ys)
        pts = []
        p = np.stack([gx, gy, np.full_like(gx, ZL[l])], -1)
        d = _pile_sdf(logs, p)
        e = 0.004
        near = (d > 0.0) & (d < 0.009) & (np.abs(gx) < 0.3) & (gy > 0.02)
        iys, ixs = np.nonzero(near)
        q = p[iys, ixs]
        if len(q):
            nx = (_pile_sdf(logs, q + (e, 0, 0)) - _pile_sdf(logs, q - (e, 0, 0))) / (2 * e)
            ny = (_pile_sdf(logs, q + (0, e, 0)) - _pile_sdf(logs, q - (0, e, 0))) / (2 * e)
            for k in np.nonzero(ny > -0.2)[0]:
                pts.append((l, ixs[k] * step + 0.5 * step, iys[k] * step + 0.5 * step, float(nx[k]), float(-ny[k])))
        return pts

    def _find_cracks(self, logs: np.ndarray) -> None:
        """Places a crack jet or a pop of sparks can come from: points just above a log in each slice, with
        the way out of the wood (scalar-cell coords)."""
        pts = []
        for l in range(NL):
            pts += self._crack_slice(logs, l, 4)
        self.cracks = pts or [(1, GW * 0.5, GH * 0.8, 0.0, -1.0)]

    # ------------------------------------------------------------------ the fuel: geometry and the slow decisions
    def _lay_coals(self, logs: np.ndarray) -> None:
        """The bed's lumps for the next trace, from the bed as it is (a small read-back, once a trace)."""
        c = fp_coals(lay_coals(self.sites, self.bed.get(), np.asarray(logs, np.float64)), self.fp)
        buf = np.zeros(MAXCO * 8, np.float32)
        buf[:c.size] = c.reshape(-1)
        self.coals.set(buf)
        self.ncoal = len(c)

    def _trace(self, bufs: list, logs_gpu, y0: int, rows: int, ns: int = 4, x0: int = 0, cols: int = 0) -> None:
        """Trace rows y0 .. y0 + rows of the picture's pre-pass into bufs, for the pile logs_gpu (all of each row,
        or `cols` columns of it from x0)."""
        w, h = self.w, self.h
        launch_2d(self.k["lf_gbuf"], cols or w, rows, (bufs[0], bufs[1], bufs[2], np.int32(w), np.int32(h), logs_gpu,
                                                      np.int32(MAX_LOGS), self.camp, self.lights, bufs[3], bufs[4],
                                                      self.fA, np.int32(y0), self.coals, np.int32(self.ncoal),
                                                      np.int32(ns), np.int32(x0)))

    def _log_rect(self, g: np.ndarray) -> tuple:
        """The part of the picture a log takes up, with the floor under it: x0, y0, x1, y1 in pixels (unclipped)."""
        tanh, asp, shift = self.proj
        e = np.stack([g[0:3], g[0:3] + g[6] * g[3:6]])
        r = float(g[7]) + 0.004
        pts = (e[:, None, :] + r * np.array([(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])[None]).reshape(-1, 3)
        fl = pts.copy()
        fl[:, 1] = 0.0                                   # (its shadow and its glow on the floor go with it)
        pts = np.concatenate([pts, fl])
        t = np.maximum(CAM[2] - pts[:, 2], 0.05)
        x = ((pts[:, 0] - CAM[0]) / (t * tanh * asp) + 1.0) * 0.5 * self.w
        y = (1.0 - ((pts[:, 1] - CAM[1]) / t - shift) / tanh) * 0.5 * self.h
        return float(x.min()), float(y.min()), float(x.max()), float(y.max())

    def _live_trace(self) -> bool:
        """Something in the pile is moving: the part of the picture it moves in is drawn again this frame, in
        place, so it moves as the bodies do (60 times a second, not a strip-trace's seven).  Quick samples while it
        moves; when it stops, the whole picture is traced again at full quality behind and swapped in.  True when
        it drew."""
        tgt, shown = self.tgt, self.logs_h
        box = None
        for j in range(MAX_LOGS):
            a, b = shown[j].astype(np.float64), tgt[j]
            if a[7] <= 0 and b[7] <= 0:
                continue
            if a[7] > 0 and b[7] > 0:
                far = max(float(np.abs(a[0:3] - b[0:3]).max()),
                          float(np.abs(a[0:3] + a[6] * a[3:6] - b[0:3] - b[6] * b[3:6]).max()))
                if far < 2.5e-4 and (j not in self.crumble or abs(a[7] - b[7]) < 2.5e-4):
                    continue                             # (a pixel at 4K; burning thinner is the slow re-trace's)
            for g in (a, b):
                if g[7] > 0:
                    r = self._log_rect(g)
                    box = r if box is None else (min(box[0], r[0]), min(box[1], r[1]), max(box[2], r[2]), max(box[3], r[3]))
        if box is None:
            return False
        pad = 12
        x0, y0 = max(int(box[0]) - pad, 0), max(int(box[1]) - pad, 0)
        x1, y1 = min(int(box[2]) + pad + 1, self.w), min(int(box[3]) + pad + 1, self.h)
        new = tgt.astype(np.float32)
        self.logs_h = new.copy()
        self.cur = tgt.copy()
        self.logs.set(new.reshape(-1))
        self.rt = None                                   # (a slow trace under way is of a pile that has moved on)
        self.rt_rough = True                             # ... and one is owed when this stops
        for j in range(MAX_LOGS):
            if self.pending[j] and new[j, 7] > 0:
                self.pending[j] = False
        if x1 > x0 and y1 > y0:
            area = (x1 - x0) * (y1 - y0)
            ns = 4 if 4 * area <= 0.45e6 else (2 if 2 * area <= 0.45e6 else 1)
            self._trace([self.g0, self.g1, self.g2, self.g3, self.g4], self.logs, y0, y1 - y0, ns, x0, x1 - x0)
        return True

    def _swap_trace(self, logs: np.ndarray) -> None:
        """A finished trace becomes the picture, and its pile the one the gas and the fuel see."""
        front = [self.g0, self.g1, self.g2, self.g3, self.g4]
        self.g0, self.g1, self.g2, self.g3, self.g4 = self.gback
        self.gback = front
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
            job = self.crack_job
            job["pts"] += self._crack_slice(job["G"], job["l"], 8)
            job["l"] += 1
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
            if far < 4e-4 and not self.rt_rough and self.fuel_t - self.rt_fuel_t < 150.0:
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
            return                                       # (its bands from the next frame on)
        rt = self.rt
        rows = -(-h // self.rt_frames)
        self._trace(self.gback, rt["Gg"], rt["row"], min(rows, h - rt["row"]), self.rt_ns)
        rt["row"] += rows
        if rt["row"] >= h:
            self._swap_trace(rt["G"])
            self.rt = None

    def _new_log_pose(self) -> np.ndarray:
        """Where a hand puts the next log: across two that lie side by side (logpile.where_to_lay)."""
        rng = self.rng
        n = self.fp["new_log"]                           # (the fireplace's own size of log)
        return fp_fit(where_to_lay(self.tgt, rng, float(rng.uniform(*n["length"])), float(rng.uniform(*n["radius"]))), self.fp)

    def _split(self, j: int, k: int, u: int) -> None:
        """Log j has burnt through at section u: it is two logs now, in places j and k."""
        cp = self.ctx.cp
        g = self.tgt[j].copy()
        cut = (u + 0.5) / NU
        gap = 0.004                                      # (what crumbled away at the break)
        a, b = g.copy(), g.copy()
        a[6] = g[6] * cut - gap
        b[0:3] = g[0:3] + (g[6] * cut + gap) * g[3:6]
        b[6] = g[6] * (1.0 - cut) - gap
        n = NV * NU
        ia = cp.asarray(np.minimum((np.arange(NU) * cut).astype(int), NU - 1))
        ib = cp.asarray(np.minimum((cut * NU + np.arange(NU) * (1.0 - cut)).astype(int), NU - 1))
        for arr in (self.fA, self.fA1, self.fB, self.fC):
            m = arr[j * n:(j + 1) * n].reshape(NV, NU, 4).copy()
            arr[j * n:(j + 1) * n] = m[:, ia, :].reshape(-1, 4)
            arr[k * n:(k + 1) * n] = m[:, ib, :].reshape(-1, 4)
        self.lx_h[k] = self.lx_h[j]
        self.lx.set(self.lx_h.reshape(-1))
        self.pile.put(j, a)
        self.pile.put(k, b)
        self.tgt[j], self.tgt[k] = a, b
        self.split_t[j] = self.split_t[k] = self.fuel_t
        self.next_pop = min(self.next_pop, 0.0) - 0.2    # it goes with a crack and a burst of sparks
        log.info("log_fire: a log breaks in two (%.0f + %.0f cm)", 100 * a[6], 100 * b[6])

    def _put_log(self, j: int, K: dict, pose: np.ndarray) -> None:
        """A fresh log goes on, in slot j, to lie as `pose`: cold, with its moisture; it comes down onto the pile."""
        r = float(pose[7])
        self.pile.lay(j, pose, lift=0.62)                # held above the picture, lowered until it touches, let go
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
        self.lx_h[j] = (r, 1.0, 0.0, 0.0)
        self.lx.set(self.lx_h.reshape(-1))
        self.pending[j] = True
        self.last_add = self.fuel_t
        self.next_pop = min(self.next_pop, 0.0) - 0.25   # it lands in a shower of sparks

    def _kindle(self) -> None:
        """The fire is all but out and there is wood to burn: it is raked together and lit again in the middle."""
        cp = self.ctx.cp
        x = (np.arange(BW) + 0.5) / BW * BED[2] + BED[0]
        z = (np.arange(BD) + 0.5) / BD * BED[3] + BED[1]
        g = cp.asarray(np.exp(-(x[None, :] / 0.16) ** 2 - (z[:, None] / 0.10) ** 2).astype(np.float32))
        b = self.bed.reshape(BD, BW, 4)
        b[..., 0] = cp.maximum(b[..., 0], 0.85 * g)
        b[..., 1] = cp.maximum(b[..., 1], 1.0 * g)
        b[..., 2] *= 1.0 - 0.7 * g

    def _crumble(self, dt: float) -> None:
        """A spent piece going into the bed: thinner each frame for CRUMBLE_S, then gone (its char is the bed's)."""
        for j in list(self.crumble):
            c = self.crumble[j]
            c[0] += dt
            f = min(c[0] / CRUMBLE_S, 1.0)
            r = c[1] * (1.0 - f * f * (3.0 - 2.0 * f))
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

    def _fuel_tick(self, K: dict, add: bool) -> None:
        """About once a second: read what the logs are doing, and decide the slow things: how thin each has
        burnt, which is spent and falls into the bed, how the rest settle, whether a new log goes on."""
        S = self.fsum.get().reshape(MAX_LOGS + 1, 16)
        self.fsum_h = S
        G = self.tgt
        self.drop_j = -1
        live = [j for j in range(MAX_LOGS)
                if self.lx_h[j, 1] > 0 and not self.pending[j] and self.logs_h[j, 7] > 0 and G[j, 7] > 0]

        def breaks(j):                                   # spent: it crumbles, and what is left goes into the bed
            # ... over a second or two, not between one frame and the next (owner, 21 Dec: "in a weird sudden
            # clumsy way"): it sinks into itself as _crumble thins it, and whatever lay on it comes down with it
            self.drop_j = j                              # (its char is the bed's from now, under where it lies)
            self.crumble[j] = [0.0, float(G[j, 7])]

        # A log does not burn evenly: where the fire is hottest it necks, and where it has all but burnt through it
        # breaks in two.  The halves are logs of their own from then on (each keeps its half of the surface map)
        # and fall as the pile lets them.  A log that is spent (a stick of charcoal: that does not hold together)
        # goes the same way, in two, then each half again, and only the short ends crumble into the bed: a log
        # leaves the fire in pieces, over minutes, not all at once.  One break or crumble a tick.
        free = [j for j in range(MAX_LOGS) if self.lx_h[j, 1] <= 0 and self.cur[j, 7] <= 0 and self.logs_h[j, 7] <= 0
                and G[j, 7] <= 0]
        sec, busy = None, any(self.pending)
        busy = busy or bool(self.crumble)
        for j in live:
            if j in self.crumble:
                continue
            r = float(self.lx_h[j, 0] * (S[j, 0] + S[j, 1]))
            spent = S[j, 0] < 0.12 or r < 0.014
            since = self.fuel_t - self.split_t[j]
            if self.drop_j < 0 and not busy and G[j, 6] >= 0.16 and len(free) > 1 and since >= 120.0:
                if sec is None:
                    A = self.fA.get().reshape(MAX_LOGS, NV, NU, 4)
                    sec = (A[..., 1] + A[..., 2]).mean(1)                 # wood + char left, along each log
                e = NU // 6
                u = e + int(np.argmin(sec[j, e:NU - e]))
                neck = float(self.lx_h[j, 0]) * float(sec[j, u - 1:u + 2].mean())
                if spent or neck < 0.016 or (neck < 0.024 and neck < K["F_BREAK"] * r):
                    self._split(j, free[0], u)
                    busy = True                          # (one a tick)
                    continue
            if spent:
                if self.drop_j < 0 and not busy and since >= 60.0:
                    breaks(j)
                    busy = True
                continue
            if abs(r - G[j, 7]) > 1e-4:
                G[j, 7] = r
                self.pile.set_radius(j, r)               # (the pile looks again once it adds up to something)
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
        self.flame_now = gas if dtk is None else self.flame_now + (gas - self.flame_now) * (1.0 - math.exp(-dtk / 30.0))
        if self.fuel_t < 120.0 or dtk is None:
            self.flame_peak = max(self.flame_peak, self.flame_now, 1e-9)
        self.flame_level = self.flame_now / self.flame_peak
        fresh = any(S[j, 0] > 0.9 and S[j, 6] < 0.2 for j in live) or any(self.pending)
        alight = float(S[MAX_LOGS, 3]) >= 0.03 or any(S[j, 6] >= 0.05 for j in live)
        auto = K["F_ADD_AT"] > 0 and self.flame_level < K["F_ADD_AT"] and alight and self.wood_left < 0.8 \
            and not fresh and self.fuel_t - self.last_add > 300.0
        add = self.add_req
        want = add or auto
        if K["F_ADD_AT"] > 0 and float(S[MAX_LOGS, 3]) < 0.03 and self.fuel_t - self.last_kindle > 1800.0 \
                and all(S[j, 6] < 0.05 for j in live) and (live or slots):
            self._kindle()
            self.last_kindle = self.fuel_t
        if want and not slots and self.drop_j < 0 and not any(self.pending) and not self.crumble:
            # no room: the poker goes in first, and the most burnt log is broken up into the bed
            # (asked for: whatever is well burnt will do; and with eight sound logs on, the hearth is full)
            old = [j for j in live if G[j, 7] > 0 and S[j, 0] < (0.7 if add else 0.45)]
            if old:
                breaks(min(old, key=lambda j: S[j, 0]))
            elif add:
                log.info("log_fire: no log goes on: the hearth is full of sound wood")
                self.add_req = False
        if want and slots and not any(self.pending):
            self.why_add = "asked for" if add else ("flames at %.0f%% of a full fire's, wood %.0f%%, pile %.0f cm high"
                                                    % (100 * self.flame_level, 100 * self.wood_left, 100 * self.pile.top()))
            log.info("log_fire: a log goes on (%s)", self.why_add)
            self._put_log(slots[0], K, self._new_log_pose())
            self.add_req = False
        self.tgt = self.pile.poses()
        self.jet_cand = [(float(S[j, 8]), int(S[j, 11]), float(S[j, 9]), float(S[j, 10]), float(S[j, 12]), float(S[j, 13]))
                         for j in range(MAX_LOGS) if S[j, 8] > 0.25]
        glow = float(S[MAX_LOGS, 3]) * 6.0 + float(sum(S[j, 4] for j in range(MAX_LOGS))) / 6.0 * 3.0
        self.emb_level = min(max(0.15 + glow, 0.15), 1.1)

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
        K = self._knobs(p)
        e = _clamp01(p["energy"])
        size = _clamp01(p["fire_size"])
        dts = dt * max(float(p["speed"]), 0.0)
        rng = self.rng
        self._ramp(p["warmth"], K["LUT_GAMMA"])
        pulse = _clamp01(p["pulse"])
        self.puff += (pulse - self.puff) * (1.0 - math.exp(-dt / 0.12)) if dt > 0 else 0.0
        t = self.t
        # how hard it burns for the fuel it has; that it builds and settles is now the fuel's doing
        vig = (0.45 + 0.75 * size) * (0.55 + 0.75 * e)
        dtf = dts * max(float(p["burn_speed"]), 0.0)
        P[I["FDT"]] = dtf
        P[I["FRT"]] = dts
        P[I["FK0"]] = K["F_K0"] / 60000.0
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
        P[I["FVIG"]] = vig * K["F_GAS"] * GAS_NL
        P[I["FEMB"]] = self.emb_level
        P[I["FDROPJ"]] = self.drop_j
        P[I["FCOG"]] = K["F_COG"]
        P[I["FSHED"]] = K["F_SHED"]
        P[I["FKCB"]] = K["F_KCB"]
        P[I["FUNDER"]] = K["F_UNDER"]
        P[I["FBEDR"]] = K["F_BEDR"]
        dr = float(p["draught"]) * self.fp["draught"][0] + self.fp["draught"][1]     # (the fireplace's air)
        for l in range(NL):
            zs = (ZL[l] - ZL[0]) / 0.14                     # sheets 14 cm apart are as far out of step as before
            g = (math.sin(t * 0.37 + 1.9 * zs) + 0.7 * math.sin(t * 0.93 + 0.7 * zs + 2.0)
                 + 0.5 * math.sin(t * 2.31 + 3.1 * zs)) / 2.2
            P[I["GUST0"] + l] = dr * (0.9 / CELL) * (g + 0.5 * math.sin(t * 0.11))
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
        P[I["RK2"]] = K["RK2"]
        P[I["PATH"]] = K["PATH"]
        P[I["SPONGE"]] = K["SPONGE"]
        P[I["HOURG"]] = K["HOURGLASS"]
        P[I["TURB2"]] = K["TURB2"] * (0.6 + 0.8 * e)
        P[I["TURB2R"]] = K["TURB2_HZ"]
        P[I["TURB2T"]] = K["TURB2_TOP"]
        P[I["TURB2D"]] = K["TURB2_D"] / (DOM_W / GW)
        P[I["SEED"]] = float(self.seed % 9973)

        # crack jets: gas hissing from a split for a few seconds
        if dts > 0:
            self.next_jet -= dts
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
            jt["age"] += dts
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
        if dts > 0 and draw:
            ck = float(p["crackle"]) * (0.5 + 1.0 * e) * (0.6 + 0.8 * vig)
            self.next_pop -= dts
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
        nsub = min(2 * MAX_SUB, max(1, int(math.ceil(dts * round(K["SUB_HZ"] / 60.0) * 60.0 - 1e-6))))
        # ... of the stream's own frame.  When the renderer holds this scene to every second or third frame because
        # it ran late, a render covers two or three frames' time: taking two or three times the steps made each
        # render cost that much more, so it measured as too dear for ever and never came back to every frame
        # (seen 21 Dec: 30 fps for good after one busy second).  A held render takes one frame's steps, longer.
        if self.dt_frame is not None and dt > 1.5 * self.dt_frame:
            nsub = min(nsub, max(1, int(math.ceil(self.dt_frame * (dts / dt) * round(K["SUB_HZ"] / 60.0) * 60.0 - 1e-6))))
        hs = min(dts / nsub, 1.0 / 50.0)
        P[I["H"]] = hs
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
        # is how smoky the fuel is (0.25: ordinary dry logs).  Wood that is hot but not alight is the fuel model's
        # to say (its map goes in at surf_smoke); until it does, that source is off.
        amt = (max(K["SMOKE"], 0.0) / 0.25) ** 1.5
        P[I["SMKSOOT"]] = K["SMOKE_SOOT"] * amt * 0.015
        P[I["SMKFUEL"]] = K["SMOKE_FUEL"] * amt
        P[I["SMKSURF"]] = K["SMOKE_SURF"] * amt * 0.3
        P[I["SMKT"]] = K["SMOKE_T"]
        P[I["SMKTHIN"]] = K["SMOKE_THIN"]
        P[I["SMKSPREAD"]] = min(K["SMOKE_SPREAD"] * nsub * 120.0 / K["SUB_HZ"], 1.0)   # (set per 120 Hz step)
        P[I["HSM"]] = hs * nsub
        P[I["SMKFLUE"]] = K["SMOKE_FLUE"] / CELL
        self.P.set(P)

        k, Pg = self.k, self.P
        # the fuel's step, the bed's, and where the gas comes from this frame
        self.fuel_t += dtf
        launch_2d(k["lf_fuel"], NU, NV * MAX_LOGS, (self.fA, self.fA1, self.fB, self.fC, self.logs, self.lx, self.s[0],
                                                     self.va, self.phi, self.bed, Pg))
        self.fA, self.fA1 = self.fA1, self.fA
        launch_2d(k["lf_bed"], BW, BD, (self.bed, self.bed1, self.logs, self.fA, self.fB, self.phi, Pg))
        self.bed, self.bed1 = self.bed1, self.bed
        launch_2d(k["lf_src"], GW, GH * NL, (self.geo, self.gsm, self.logs, self.fA, self.fB, self.fC, self.bed, Pg))
        self.drop_j = -1
        add = bool(p.get("add_log", False))
        self.add_req = self.add_req or (add and not self.add_was)
        self.add_was = add
        if self.pile.awake:                              # something in the pile is moving (else this costs nothing)
            self.pile.step(dt)
            self.tgt = self.pile.poses()
        if self.crumble:
            self._crumble(dt)
        live = self._live_trace()                        # what is moving is drawn where it is, every frame
        if self.frame % 32 == 0:                         # (one of the fuel's slower jobs a frame, never two)
            k["lf_fsum"]((1,), (MAX_LOGS + 1,), (self.fA, self.fB, self.logs, self.bed, self.fsum, Pg))
            self._fuel_tick(K, self.add_req)
        elif not live:
            self._retrace_step(dt)
        for _ in range(nsub):
            sa, sb, so = self.s
            launch_2d(k["lf_vel"], VW, VH * NL, (self.va, self.vb, sa, self.geo, Pg))
            launch_2d(k["lf_conf"], VW, VH * NL, (self.vb, self.va, sa, Pg))
            launch_2d(k["lf_div"], VW, VH * NL, (self.va, self.dv, sa, self.q, Pg))
            for _ in range(JACOBI // JK):
                k["lf_jacobik"]((VW // 16, VH * NL // 16, 1), (16, 16, 1), (self.pa, self.pb, self.dv))
                self.pa, self.pb = self.pb, self.pa
            launch_2d(k["lf_proj"], VW, VH * NL, (self.va, self.vb, self.pa))
            self.va, self.vb = self.vb, self.va
            launch_2d(k["lf_sca"], GW, GH * NL, (sa, sb, self.va, Pg))
            launch_2d(k["lf_scb"], GW, GH * NL, (sa, sb, so, self.q, self.va, self.geo, Pg, self.gsm))
            self.s = [so, sb, sa]
        # smoke is slow and soft: carried once a frame over the frame's whole time, not at every physics step
        launch_2d(k["lf_smoke"], VW, VH * NL, (self.m[0], self.m[1], self.s[0], self.va, self.geo, Pg, self.gsm))
        self.m.reverse()

    # ------------------------------------------------------------------ render
    def render(self, t_local: float, dt: float, out) -> None:
        if dt > 1e-4:
            self.dt_frame = dt if self.dt_frame is None else min(self.dt_frame, dt)
        p = self.step_params(dt)
        # Another fireplace is another fire, laid afresh: the picture goes to black first, the new fire is laid in
        # the dark, and it comes up (owner, 21 Dec: "manage transitions more smoothly (e.g. fade to black, fade
        # from black)").
        fdt = min(max(dt, 0.0), 0.05)
        if p.get("style", self.fp["name"]) != self.fp["name"]:
            self.fade = max(self.fade - fdt / FADE_OUT_S, 0.0)
            if self.fade <= 0.0:
                self.setup(self.ctx, dict(self.easer.target))
                p = self.step_params(0.0)
        elif self.fade < 1.0:
            self.fade = min(self.fade + fdt / FADE_IN_S, 1.0)
        P, I = self.Ph, P_IDX
        K = self._knobs(p)
        e = _clamp01(p["energy"])
        P[I["GAIN"]] = K["GAIN"]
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
        P[I["EMBG"]] = 30.0 * float(p["embers"])
        P[I["EMBT"]] = 0.58 + 0.05 * e
        P[I["EMBL"]] = 0.55 * float(p["surround"])
        P[I["SPKG"]] = 22.0
        P[I["SPKR"]] = K["SPARK_RATE"] * float(p["crackle"]) / 0.4
        P[I["EDGE"]] = 0.06
        P[I["SHUT"]] = K["SHUTTER"] * min(max(0.5 * dt, 1.0 / 120.0), 1.0 / 100.0) if dt > 0 else 0.0
        fd = self.fade * self.fade * (3.0 - 2.0 * self.fade)
        P[I["GAINOUT"]] = min(max(float(p["intensity"]), 0.0), 2.0) * fd * fd      # (squared: the gain is of light)
        P[I["SMKLIT"]] = 0.9 * K["SMOKE_LIT"]
        P[I["SMKTAU"]] = K["SMOKE_TAU"]
        P[I["SMKAMB"]] = K["SMOKE_AMB"] * float(p["surround"])
        P[I["SMKVH"]] = 2.0 * self.cam[1] * self.fp["cam"][2]                # metres of height the screen shows at the fire
        self._advance(p, dt)
        k, w, h = self.k, self.w, self.h
        launch_2d(k["lf_emit"], EW, EH * NL, (self.s[0], self.q, self.E0, self.lut, self.P, self.va, self.geo))
        launch_2d(k["lf_shut"], EW, EH * NL, (self.E0, self.E, self.va, self.P))
        k["lf_sparks"](((NSPK + 63) // 64,), (64,), (self.sp, self.va, self.E, self.lut, self.P, np.int32(NSPK),
                                                         self.s[0], self.geo))
        sz = self.mip_sz
        launch_2d(k["lf_pre"], sz[0], sz[1], (self.E, self.mip[0], np.int32(sz[0]), np.int32(sz[1]), self.g2,
                                             np.int32(w), np.int32(h), self.P))
        k["lf_chain"]((1, 1, 1), (32, 32, 1), (*self.mip, self.sz, self.phi, self.P))
        launch_2d(k["lf_smup"], GW, GH * NL, (self.m[0], self.mu))
        launch_2d(k["lf_comp"], w, h, (self.g0, self.g1, self.g2, self.E, self.mip[0], self.mip[1], self.phi, self.lut,
                                      self.buf, np.int32(w), np.int32(h), np.int32(sz[0]), np.int32(sz[1]),
                                      np.int32(sz[2]), np.int32(sz[3]), self.P, self.mu, self.g3, self.g4,
                                      self.fA, self.fB, self.bed))
        present(self.ctx, self.buf, out)

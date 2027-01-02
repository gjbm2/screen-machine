"""The moon jelly's meshes for Unreal, and the numbers of its look: writes <workspace>/assets/jellies/ (glb, jellies.json). No Unreal and no graphics card.
What the points mean: aquarium/handover/jellies-contract.md, section 0.

    nice -n 19 python -m aquarium.tools.jellies_export [mesh] [spec] [check]     # default: all three
    JELLIES_MESH=SM_JellyMoonNext ... jellies_export mesh check                  # a mesh under work: other files beside the live ones, and no spec

A mesh that is being worked on has another name until it is published (aquarium/handover/wip/jellies/look3-plan.md, stage 6): with JELLIES_MESH set
the animal's three files are written and checked under that name, SM_JellySpecks and jellies.json are left alone, and `spec` refuses. In Unreal a draft
of aq_jellies.py names it (jellies_still --draft), and jellies_private draws it in the private project.

The shader puts every point where the texture of points says, so a rest position only has to be sensible: an open bell 26 cm across, its threads and arms
hanging, origin at the crown. Frame as docs/AQUARIUM.md: metres, back +Y; seen from above the meridians go round as the page's do, x = cos a, z = -sin a,
so that the outside is each sheet's front here and in the scene.

Two coordinate sets in 32-bit floats, and no colours:
  part (UV1.x)      UV0.x                 UV0.y                 UV1.y
  0 outer skin      u, 0 crown .. 1 rim   turn 0..1, seam doubled   0
  1 under sheet     u                     turn                  0
  2 thread          along 0..1            side 0 or 1           0 .. 1: its place round the rim; below 0: a loose thread of an arm, -(arm + share across)
  3 mouth arm       along 0..1            across 0..1           arm 0-3
  3 its second lips along 0..1            0 its root .. 1 its hem   arm + 4 (the lip on the one side of the blade), arm + 8 (on the other)
  4 rim line        side 0 or 1           turn                  0
  5 fringe          along 0..1            turn, seam doubled    0
A thread's UV1.x is 2 + (how many of the nearest mesh's threads it stands for) / 100; an arm's is 3 + (its steps along) / 1000, so that the shader
makes no frill finer than the mesh can bend (a second lip has steps of its own, fewer).
An arm's columns stand where the sheet bends (columns()): the shader takes UV0.y as it is. Its second lips (the realism pass's stage 6) are two more
strips an arm, one inside each gathered lip, on the two nearer levels; the pixel shader fades them out before the farthest level, which has none.
The fringe (1 Jan) is one curtain hanging from the rim between the 32 simulated strands: its hundreds of hairs are drawn in it by the pixel shader,
each smoothed over the pixel it falls in, so that they are single hairs close by and an even veil far off, and never crawl. A few real threads stray
across it.
Specks: one quad each; UV0 = the corner (0/1, 0/1), UV1 = (texel, row).
"""
from __future__ import annotations

import json
import math
import os
import struct
import sys

import numpy as np

from aquarium.tools import unreal_run as ur
from aquarium.tools.common import assets, win

OUT = assets() / "jellies"
TAU = 2 * math.pi
RADIUS = 0.13                                   # the open bell of a middling animal, metres

# The look: what the materials' vectors are set to (jellies.json, "look" and "scene"). Lengths in open bell radii unless they say otherwise.
# "Depth" below is optical depth: every sheet adds how much stuff the line of sight crosses there, and beside it that depth times the light that
# reaches it; the grade resolves the sums once a pixel (jellies_grade.hlsl): the pile is opaque by 1 - exp(-1.25 x depth) and as bright as its mean
# light. So nothing burns out where sheets pile up, and a dense thing in dim light is dim: a depth of 0.3 shows as a third of full, 1 as seven
# tenths, 3 as opaque. The owner's picture of 1 Jan, in these units: the dome's face 0.35, its edge 0.6 to 1.15, the margin 0.7 to 1.3, a
# gonad 0.9, a canal's line 0.45, a hair 0.06, an arm's flat 0.1 to 0.2 and its folds 1.6 (research_notes/Aquarium views/jellies-anatomy-look.md).
LOOK = {
    "Gel": (0.21, 0.065, 0.75, 1.0),            # the gel's thickness on the bell's axis, in radii, for a middling animal (each its own, 0.85 to 1.15 of it: jellies_move, deep(): nearly even to the shoulder, then falling to the margin as 1 - u^4.5. 0.17 with (1 - u^2)^0.75 until stage 4 of the realism pass: a lens, thin at the shoulder, where a moon jelly is thick); its depth, a radius of the way through it (0.40 until then: a milky dome. Gel is nearly water: what shows of a bell is its two skins, and the band between them must stay clear); how much more of it on the lamp's side; 1: every sheet adds or takes away its distance
    "Fold": (0.035, 0.35, 1.3, 22.0),           # how deep the rim pleats when shut; how ragged its edge; THE LAST TWO MEAN NEW THINGS (2 Jan, stage 2): how full an arm's lips are gathered (1 = the hem about 1.3 times the middle's length; past 1.57 a ruffle overhangs), and how many waves the middle ruffle has along an arm (the big one has 0.45 of them, the crimp drawn in the pixel 3.1 times)
    "Thread": (0.0022, 320.0, 0.90, 0.75),      # the fringe: half a hair's width; how many hairs round the rim; how much of a strand's length the longest take; a hair's depth (0.0026, 240, 0.80 and 0.30 until stage 8: a sparse blue picket, each hair too thin to pale; the owner's picture has a fine, dense, white curtain)
    "Arm": (0.0030, 0.10, 3.4, 2.6),            # an arm's loose threads: half the width, depth; THE LAST TWO MEAN NEW THINGS (2 Jan, stage 2): the blade's depth (times 0.024: its middle is 2.8 times that, its lip 0.45), and its rolled hem's (times 0.11)
    "Rim": (0.0060, 0.85, 1.5, 0.10),           # the margin's line as a ribbon: half the width, depth; the line drawn in the sheet; the outer skin's line at the silhouette, over its film's own (its width is two pixels, in jellies_light: with the film's own edge it stands at about 1.2 of the bell's inside, as in the owner's picture)
    "Power": (1.0, 3.0, 1.7, 0.55),             # depth: outer skin (a film: next to nothing face on, a line at the silhouette), under sheet (the inner bowl, the pale body of the animal), canals, gonads. (1.4 and 2.0 until stage 4: with a thicker fill in the skin. Tuned with Gel.y and Rim.w on pictures, along a line across the dome's edge beside the owner's picture: line 1.2 of the inside, the band behind it 0.3 to 0.4 of it. Gonads 0.9 until stage 8: four rings were the first thing seen on a face-on animal)
    "Lamp": (1.0, 1.0, 0.4, 1.15),              # how much of the lamp's fall-off is drawn across one animal (the lamp itself: the world's, scene/jellies.json "lamp"); the power that holds near and far animals together (1: as the lamp falls. 0.5 until the realism pass's stage 0: every animal was as bright as the next, and the tank had no depth); how much of the day's boost (MPC Body) the animals take, as a power; the most light one animal takes, a soft ceiling on the lamp and the day together (jellies_place.hlsl: without it the bodies right under the bar, and all the near ones by day, went past white in patches. 1.25 until stage 8: with the bell's milk an animal under the bar is dense over far more of its face, and in the engine's recording the largest patch over 300 nits grew from about 700 px to 1,500; at 1.15 the brightest hundredth of the picture is where it was, and the dim animals, which are below half of this, are as they were)
    "Depth": (0.75, 0.45, 1.10, 0.75),          # how fast the light dies away behind the glass, a metre; where things begin to go out of focus, and over how far (m); how much light reaches the animals (0.75: the brightest animal stays where it was with the lamp's power at 1; it multiplies light, not depth, since the realism pass). THE SECOND IS ALSO THE LENS'S (stage 3; jellies_grade.hlsl): the picture is sharp from the glass to that many metres behind it, and the grade's blur grows from there. (The third still widens lines a little far back, in the animals' own shader, at most 2 pixels: it keeps fine lines from shimmering under the blur)
    "Pale": (0.0, 0.0, 0.06, 0.0),              # (the first two are no longer read: until the realism pass they were the lamp's hue in the gel and in the lines, a sheet at a time; the colour is now the grade's, Hue below); how much of the lamp's hue is in the gonads, as a power of it
    "Hue": (0.92, 0.05, 8.0, 2.0),              # the colour, picked once a pixel by the grade from how dense the pile of tissue is: how much of the lamp's hue where it is thin; where it is dense; the power by which it pales between them (higher: sooner); how bright the pure hue is beside white (1: a blue arm is a dark cut-out; 2: it glows. Higher and the bodies' blue passes the HDR pass's knee). 0.08 and 1.7 until stage 3 of the realism pass: everything but rims and gonads was one saturated blue, a blue line drawing beside the owner's picture, whose animal is near white with only the thin dome tinted. At 8 a sheet of depth 0.2 (an arm's middle, a fold) is already pale; the clear band, the lips and the hairs keep the hue
    "Film": (1.26, 6.0, 1.0, 0.25),              # the camera and the gel: exposure; its shoulder (straight to about 0.7 of full, then rolling off: the higher the later and harder; the soft 1 - exp it replaces left nothing over the HDR knee once the tissue had its own. The TVs' HDR pass opens a pixel by its BRIGHTEST channel from 0.6 of full, SMHdr.usf, and a blue body's blue runs far ahead of its brightness: at 9 whole dome limbs stood at 350 nits in the engine's recording, at 6 the bodies stay under and the lines pass. Judge it with the pass's own rule, not by luminance); how much a dim light holds the paling back, as a power of it (0: colour by density alone, and a pile of dim animals is a dull grey-cream, pale and dark at once. 1: a far animal is blue all through, lines and all, which is what a camera does, but sharp and unblurred it read as a flat blue disc. 0.5: the pile stays blue and a far animal keeps lighter lines. Stage 3 of the realism pass, once far animals are soft, may raise it. IT DID, TO 1: soft, a far animal that is blue all through is a ghost behind the pale near ones, and the tank has a front and a back in colour too; the dim animals at the bottom keep the lamp's blue with paler lines); how much of the gel's depth counts as stuff in the way (gel is nearly water: at 1 a dome was one chalky fill, at 0.25 it keeps the lamp's hue along its clear limb)
    "Shade": (2.0, 0.30, 0.33, 0.45),           # the bell's own shade and the glass (stage 4 of the realism pass; jellies_place, jellies_light): how much more of the lamp's light the tissue stops than it shows; the share of the light that comes from every side and is never shaded (the lamp block's fill); how much of the far wall's drawing is left where it is seen through the near wall (canals and margin: at 1 a side-on bell's near and far canals cross into a net); how much more a dense sheet gives back than a thin one (milky: up to 1 + this)
    "Lens": (3.0, 15.0, 0.0, 0.0),              # the camera's lens (stage 3; jellies_grade.hlsl): its opening, cm; the widest blur disc, in pixels of a 2160-line picture
    "Own": (1.0, 1.0, 1.0, 1.0),                # no two animals alike (stage 5; 0: all alike, as before): how far each bell's own shape goes (a dent in four of ten, the margin's curl); its fringe (how far let out, how much its hairs clump); how far its arms' fullness differs (0.70 to 1.25 of Fold.z); how many have lost the end of an arm (1: one in five)
    "Gonad": (0.046, 0.055, 0.62, 0.8),         # the gonads as bodies in the gel (stage 5; jellies_light): the tube's half width, in bell radii; how far over the under sheet they lie, in radii (they shift with the view by that much, held to 0.08); the ceiling of their own light; how much of their light the tissue round them carries (half width 0.038 until stage 8: fatter, softer tubes)
    "Milk": (0.42, 0.85, 0.25, 0.10),           # the face-on animal (stage 8; jellies_light): the seen depth of the milk in the inner bowl over the crown (it follows the gel's thickness to nothing at the margin, and does not grow edge on); how much light it pays out for that depth beside the tissue (under 1: it hazes what is under it more than it shines; at 0.6 a half-lit face-on animal went back to a blue disc); how much more of the lamp the bell's tissue takes on the lamp's side than at its middle; the ceiling of the bowl's own tissue edge on (0.30 until stage 8; with the milk on top of that the nearest side-on bowl was an opaque white lampshade)
    "Line": (0.25, 1.5, 0.12, 0.45),            # lines with a weight (stage 8): the silhouette's and the margin's line away from the lamp, and on its side (1 and 1 until then: one even outline, a drawing's); the share of the gonads that is pale tissue like the bell's (the rest is their own peach; 0 until then. At 0.45 they were white rings on a lit animal: a dense pile pales by itself); how uneven the milk is (its clouds' depth)
    "Warm": (1.15, 0.72, 0.48, 0.0),             # the gonads' own colour (peach, by the owner's picture; under one lamp a real one is the lamp's hue, so it is held small. Paler than the 0.60, 0.40 of the first pass, whose curve paled each colour by itself: the one resolve does not. Over the gel's blue a weaker one is cream on a bright animal and grey-brown on a dim one)
}
SCENE = {"Speck": 0.62, "Focus": 53.0, "Grain": 1.0, "Bloom": 0.03, "Halo": 1.25, "Wall": 600.0, "Tint": (0.0402, 0.1500, 1.0)}     # the specks' light (1.7 until the realism pass: the grade now gives them the hue at Hue.w and the camera's exposure, and they are where they were); where the picture is sharp (cm behind the glass: the specks' own dots); the rest as aq_jellies.py uses them. Bloom, Halo (stage 3): the share of the light in a tight halo, and its diameter in hundredths of the picture's width: the engine's bloom at its smallest size only (aq_jellies.py, post(). Until then 0.04 over all six sizes, a haze that reached 40 pixels and more)
# rows of the skin, rows of the under sheet, steps round | the fringe's curtain: round, along | real threads: how many, steps along | an arm: along, across | an arm's second lips: along, across (None: none) | an arm's loose threads
LEVELS = [dict(bell=(20, 12, 128), curtain=(256, 10), threads=(48, 8), arms=(200, 12), lips=(128, 3), loose=(3, 8), rim=128),
          dict(bell=(12, 8, 64), curtain=(64, 5), threads=(16, 4), arms=(64, 6), lips=(64, 2), loose=(1, 4), rim=64),
          dict(bell=(7, 5, 32), curtain=(32, 3), threads=(8, 3), arms=(16, 2), lips=None, loose=(1, 3), rim=32)]
MOST = (42000, 9000, 1900)                      # triangles (the first was 34000 with 18,200 of them in 1,300 fringe threads; then 38,000 with 5,900 in the fringe and 22,400 in the arms, whose frills need twelve steps a wave: at five they were thorns. Stage 6 of the realism pass: 19,200 in the arms as before, and 6,144 in their second lips; an arm of 18 columns and second lips of 200 by 5 were drawn and timed, cost 1.35 ms of the P4000's frame against 0.5, and could not be told from these in the nearest animal's picture)
SWITCH = (190, 80)                              # the bell's width in lines of a 2160-line picture at which the next level takes over
REACH = 0.65                                    # half the box an animal is culled by, metres: it can hang any way, and the instance never turns
SPECKS = (1232, 64, 2)                          # texels a row, first row, rows
TANK = ((-4.0, 4.0), (-1.6, 1.6), (-3.0, 0.0))  # where the specks lie at rest: as much as the largest tanks need


def ring(a):
    return np.stack([np.cos(a), np.zeros_like(a), -np.sin(a)], -1)


def threads(level):
    """(places round the rim 0..1, how many each stands for). Each level keeps some of the last one's, so none of them moves when the level changes."""
    n = [lv["threads"][0] for lv in LEVELS]
    at = np.sort(((np.arange(n[0]) + np.random.default_rng(77).uniform(-0.9, 0.9, n[0])) / n[0]) % 1)
    at = (at + 0.1 * np.arange(n[0]) / n[0]) / 1.1                   # never two in one place
    for a, b in zip(n[:level], n[1:level + 1]):
        at = at[(np.arange(b) * a) // b]
    return at, n[0] / n[level]


def columns(wide):
    """Where an arm's columns stand across it, 0..1. Closer together in the two lips (the outer 0.4 of each half: JELLY::arm, seam), which curl, than
    on the blade between them, which is nearly flat but for its keel: of six columns a half, four are the lip's (with nine: six). The shader takes them as they are.
    With fewer than six a half: drawn together towards both hems by w (1.4 - 0.4 w^2), which the shader did itself until stage 6."""
    n = wide // 2
    assert wide == 2 * n
    if n >= 6:
        k = round(n / 3)
        half = np.r_[0.6 * np.arange(k) / k, 0.6 + 0.4 * np.arange(n - k + 1) / (n - k)]
    else:
        w = np.arange(n + 1) / n
        half = w * (1.4 - 0.4 * w * w)
    return np.round((np.r_[-half[:0:-1], half] + 1) / 2, 7)


def loose(level):
    """The arms' loose threads: (arm, share across), and how many each stands for."""
    n, most = LEVELS[level]["loose"][0], LEVELS[0]["loose"][0]
    across = np.random.default_rng(78).uniform(0.02, 0.98, (4, most))[:, (np.arange(n) * most) // n]
    return [(a, v) for a in range(4) for v in across[a]], most / n


class Sheets:
    """Grids of points joined into one mesh, each part with its own corners."""
    def __init__(self):
        self.p, self.f, self.n, self.uv0, self.uv1, self.count = [], [], [], [], [], 0

    def grid(self, P, uv0, uv1, crown=False):
        """P [rows, columns, 3] seen from its front with rows going down and columns to the right; crown: the first row is one place."""
        a, b = P.shape[:2]
        i, j = (g.ravel() for g in np.meshgrid(np.arange(a - 1), np.arange(b - 1), indexing="ij"))
        q = i * b + j
        w = ((i + j) % 2 == 0)[:, None]                             # the diagonal alternates, so no slant shows when it folds
        one = np.where(w, np.stack([q, q + b, q + b + 1], 1), np.stack([q, q + b, q + 1], 1))
        two = np.where(w, np.stack([q, q + b + 1, q + 1], 1), np.stack([q + 1, q + b, q + b + 1], 1))
        if crown:                                                   # one triangle there, not two
            one[i == 0] = np.stack([q, q + b, q + b + 1], 1)[i == 0]
            two = two[i > 0]
        f = np.concatenate([one, two])
        n = np.zeros((a * b, 3))
        p = P.reshape(-1, 3)
        fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
        for c in range(3):
            np.add.at(n, f[:, c], fn)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
        if crown:
            n[:b] = 0, 1, 0
        full = lambda *v: np.stack([np.broadcast_to(x, (a, b)).ravel() for x in v], -1)
        self.p.append(p); self.f.append(f + self.count); self.n.append(n)
        self.uv0.append(full(*uv0)); self.uv1.append(full(*uv1))
        self.count += a * b

    def done(self):
        return dict(zip(("points", "faces", "normals", "uv0", "uv1"), (np.concatenate(x) for x in (self.p, self.f, self.n, self.uv0, self.uv1))))


def animal(level):
    size, s = LEVELS[level], Sheets()
    up = np.array([0, 1.0, 0])
    height = lambda u: 0.42 * (1 - u ** 2.2) - 0.42                                             # noqa: E731  the page's bell at rest, crown at 0
    t = np.arange(size["bell"][2] + 1) / size["bell"][2]            # the seam doubled
    for part in (0, 1):
        x = np.arange(size["bell"][part] + 1) / size["bell"][part]
        u = (0.7 * x + 0.3 * (1 - (1 - x) ** 2))[:, None]           # closer together towards the rim, where it bends
        y = height(u) + (0 if part else 0.17 * (1 - u * u) ** 0.75)   # the mesh at rest only (its bounds; the shader places every point, deep() in jellies_move): the gel as it was until the realism pass's stage 4, so that the files stay as they are
        s.grid((u[..., None] * ring(t * TAU)[None] + y[..., None] * up) * RADIUS, (u, t[None]), (part, 0), crown=True)
    low = height(1.0)
    round_, down = size["curtain"]
    t5, a5 = np.arange(round_ + 1) / round_, (np.arange(down + 1) / down)[:, None]
    s.grid((ring(t5 * TAU)[None] + (low - 0.48 * a5)[..., None] * up) * RADIUS, (a5, t5[None]), (5, 0))
    at, many = threads(level)
    along = np.arange(size["threads"][1] + 1) / size["threads"][1]
    for a in at:
        line = ring(np.array(a * TAU)) + (low - 0.6 * along[:, None]) * up
        half = 0.012 * ring(np.array(a * TAU + TAU / 4))
        s.grid(np.stack([line - half, line + half], 1) * RADIUS, (along[:, None], np.array([[0.0, 1.0]])), (2 + many / 100, a))
    steps, wide = size["arms"]
    q, v = (np.arange(steps + 1) / steps)[:, None], columns(wide)[None]
    out = lambda a: ring(np.array((a + 0.5) * TAU / 4))                                         # noqa: E731
    across = lambda a: ring(np.array((a + 0.5) * TAU / 4 + TAU / 4))                            # noqa: E731
    half = lambda q: 0.23 * np.sin(np.pi * np.clip(0.12 + 0.8 * q, 0, 1)) ** 0.8                 # noqa: E731
    for a in range(4):
        P = (0.2 + 0.7 * q + 0 * v)[..., None] * out(a) + (half(q) * (2 * v - 1))[..., None] * across(a) + (low + 0.38 - 2.5 * q + 0 * v)[..., None] * up
        s.grid(P * RADIUS, (q, v), (3 + steps / 1000, a))
        if size["lips"]:                                            # a second lip inside each lip: UV0.y from its root on the blade to its hem, UV1.y the arm + 4 on the one side and + 8 on the other
            q2, r = (np.arange(size["lips"][0] + 1) / size["lips"][0])[:, None], (np.arange(size["lips"][1] + 1) / size["lips"][1])[None]
            for side in (1, 2):
                v2 = 0.5 + (side * 2 - 3) * (0.25 + 0.2 * r)
                P = (0.2 + 0.7 * q2 + 0 * r)[..., None] * out(a) + (half(q2) * (2 * v2 - 1))[..., None] * across(a) + (low + 0.38 - 2.5 * q2 + 0.03 * r)[..., None] * up
                s.grid((P[:, ::-1] if side == 1 else P) * RADIUS, (q2, r[:, ::-1] if side == 1 else r), (3 + size["lips"][0] / 1000, a + 4 * side))
    pairs, many = loose(level)
    along = np.arange(size["loose"][1] + 1) / size["loose"][1]
    for a, v in pairs:
        q = (0.2 + 0.4 * along)[:, None]
        line = (0.2 + 0.7 * q) * out(a) + half(q) * (2 * v - 1) * across(a) + (low + 0.38 - 2.5 * q) * up
        s.grid(np.stack([line - 0.012 * across(a), line + 0.012 * across(a)], 1) * RADIUS, (along[:, None], np.array([[0.0, 1.0]])), (2 + many / 100, -(a + v)))
    t = np.arange(size["rim"] + 1) / size["rim"]
    P = ring(t * TAU)[None] + (low + np.array([0.004, -0.004]))[:, None, None] * up
    s.grid(P * RADIUS, (np.array([[0.0], [1.0]]), t[None]), (4, 0))
    return s.done()


def specks():
    wide, first, rows = SPECKS
    lo, hi = np.array(TANK).T
    n = wide * rows
    at = lo + (hi - lo) * np.random.default_rng(33).uniform(0, 1, (n, 3))
    at[:2] = lo, hi                                                 # so the mesh's bounds are the whole tank
    corner = np.array([[0, 0], [1, 0], [1, 1], [0, 1.0]])
    P = at[:, None] + np.concatenate([(corner - 0.5) * 0.001, np.zeros((4, 1))], 1)
    row, x = np.divmod(np.arange(n), wide)
    f = (np.arange(n)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])).reshape(-1, 3)
    return {"points": P.reshape(-1, 3), "faces": f, "normals": np.tile([0, 0, 1.0], (n * 4, 1)), "uv0": np.tile(corner, (n, 1)),
            "uv1": np.repeat(np.stack([x, first + row], 1), 4, 0).astype(float)}


# ---------------------------------------------------------------- files

def write(name, m):
    """One mesh, no material, two coordinate sets in 32-bit floats."""
    blob, views, acc = bytearray(), [], []

    def add(a, ctype, kind, target, **extra):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind, **extra})
        return len(acc) - 1

    p = m["points"].astype("<f4")
    at = {"POSITION": add(p, 5126, "VEC3", 34962, min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": add(m["normals"].astype("<f4"), 5126, "VEC3", 34962),
          "TEXCOORD_0": add(m["uv0"].astype("<f4"), 5126, "VEC2", 34962), "TEXCOORD_1": add(m["uv1"].astype("<f4"), 5126, "VEC2", 34962)}
    index = add(m["faces"].astype("<u4").reshape(-1), 5125, "SCALAR", 34963)
    doc = {"asset": {"version": "2.0", "generator": "screen-machine aquarium"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
           "meshes": [{"name": name, "primitives": [{"attributes": at, "indices": index}]}], "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    path = OUT / f"{name}.glb"
    part = path.with_suffix(".part")
    part.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    part.replace(path)
    print(f"{path.name}: {len(p)} points, {len(m['faces'])} triangles, {path.stat().st_size / 1e6:.2f} MB", flush=True)


def read(name):
    """The file back again, as the importer will find it."""
    b = (OUT / f"{name}.glb").read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    doc, body = json.loads(b[20:20 + n]), b[28 + n:]

    def get(i):
        a, v = doc["accessors"][i], doc["bufferViews"][doc["accessors"][i]["bufferView"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        return np.frombuffer(body, {5126: "<f4", 5125: "<u4"}[a["componentType"]], a["count"] * wide, v["byteOffset"]).reshape(-1, wide)
    p = doc["meshes"][0]["primitives"][0]
    out = {k: get(p["attributes"][g]) for k, g in (("points", "POSITION"), ("normals", "NORMAL"), ("uv0", "TEXCOORD_0"), ("uv1", "TEXCOORD_1"))}
    return {**out, "faces": get(p["indices"]).reshape(-1, 3)}


WORK = os.environ.get("JELLIES_MESH", "")                                       # a mesh under work: its name
NAMES = [f"{WORK or 'SM_JellyMoon'}{'_L%d' % i if i else ''}" for i in range(3)]


def mesh():
    for i, name in enumerate(NAMES):
        write(name, animal(i))
    if not WORK:
        write("SM_JellySpecks", specks())


def spec():
    """What the Unreal builder reads (aq_jellies.py): the files, levels of detail, bounds, how to import, and the look."""
    if WORK:
        raise SystemExit("spec: not with JELLIES_MESH set: jellies.json is the live mesh's and everybody's")
    meshes, bounds = {}, {}
    for name in [*NAMES, "SM_JellySpecks"]:
        meshes[name] = {"folder": "Jellies", "file": win(OUT / f"{name}.glb"), "stamp": ur.stamp(OUT / f"{name}.glb"), "nanite": False, "triangles": len(read(name)["faces"])}
    for name, want, more in (("SM_JellyMoon", REACH * 100, 0), ("SM_JellySpecks", 0, 60.0)):
        p = read(name)["points"] @ ur.C.T * 100                      # centimetres, Unreal's axes
        lo, hi = p.min(0), p.max(0)
        minus, plus = (np.maximum(want + lo, 0), np.maximum(want - hi, 0)) if want else (np.full(3, more), np.full(3, more))
        bounds[name] = {"min": lo.round(2).tolist(), "max": hi.round(2).tolist(), "extend_negative": minus.round(1).tolist(), "extend_positive": plus.round(1).tolist()}
    screen = [round(2 * math.sqrt(3) * REACH / (2 * RADIUS) * w / 2160, 3) for w in SWITCH]
    d = {"textures": {}, "meshes": meshes, "bounds": bounds, "wpo_cm": {k: 0 for k in bounds},      # 0: no limit, a point may go anywhere
         "lods": {"SM_JellyMoon": {"from": NAMES[1:], "screen": [max(1.0, round(screen[0] * 1.5, 3)), *screen], "threads": [lv["threads"][0] for lv in LEVELS]}},
         "rest_radius_cm": RADIUS * 100, "look": LOOK, "scene": SCENE,
         "import": {"use_full_precision_u_vs": True, "generate_lightmap_u_vs": False, "remove_degenerates": False, "recompute_normals": False, "collision": False, "nanite": False},
         "numbers": {"POINTS": 1232, "POINT_ROWS": 80, "SPECK_TEXELS": SPECKS[0], "SPECK_ROW": SPECKS[1], "SPECK_ROWS": SPECKS[2]}}
    (OUT / "jellies.json").write_text(json.dumps(d, indent=1, default=float))
    print("jellies.json:", ", ".join(f"{k} {v['triangles']}" for k, v in meshes.items()))


def check():
    """The files read back: counts, coordinates, no triangle without a size, faces and normals agree, the levels' threads are the nearest level's."""
    kept = None
    for i, name in enumerate(NAMES):
        m, size = read(name), LEVELS[i]
        p, f, uv0, uv1 = m["points"].astype(float), m["faces"], m["uv0"], m["uv1"].astype(float)
        fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
        area = np.linalg.norm(fn, axis=1) / 2
        assert len(f) <= MOST[i], (name, len(f))
        assert f.max() == len(p) - 1 and np.unique(f).size == len(p) - 2      # each crown leaves one corner over
        assert area.min() > 1e-10, (name, area.min())                # square metres: a tenth of a millimetre square is 1e-8
        assert ((fn * m["normals"][f].mean(1)).sum(1) > 0).all()
        assert np.isfinite(p).all() and np.allclose(np.linalg.norm(m["normals"], axis=1), 1, atol=1e-3)
        assert uv0.min() == 0 and uv0.max() == 1
        part = np.floor(uv1[:, 0] + 0.5).astype(int)
        assert set(np.unique(part)) == {0, 1, 2, 3, 4, 5} and (part[f] == part[f][:, :1]).all()
        assert (m["normals"][part == 0][:, 1] > 0).all() and (m["normals"][part == 1][:, 1] > 0).all()      # the outside is the front of both sheets
        for k in (0, 1):
            a, b = size["bell"][k], size["bell"][2]
            t, q = uv0[part == k].reshape(a + 1, b + 1, 2), p[part == k].reshape(a + 1, b + 1, 3)
            assert (t[:, 0, 1] == 0).all() and (t[:, -1, 1] == 1).all() and np.allclose(q[:, 0], q[:, -1], atol=1e-7) and (np.diff(t[:, 0, 0]) > 0).all()
        at = np.unique(uv1[(part == 2) & (uv1[:, 1] >= 0), 1])
        assert at.size == size["threads"][0] and at[-1] < 1 and np.unique(uv1[(part == 2) & (uv1[:, 1] < 0), 1]).size == 4 * size["loose"][0]
        assert kept is None or np.isin(at, kept).all()
        kept = at
        many = np.unique((uv1[part == 2, 0] - 2) * 100)
        a, b = size["curtain"]
        t = uv0[part == 5].reshape(b + 1, a + 1, 2)
        assert (t[:, 0, 1] == 0).all() and (t[:, -1, 1] == 1).all() and (t[0, :, 0] == 0).all() and (t[-1, :, 0] == 1).all()
        assert np.allclose(np.unique((uv1[(part == 3) & (uv1[:, 1] < 3.5), 0] - 3) * 1000), size["arms"][0], atol=1e-3)
        assert not size["lips"] or np.allclose(np.unique((uv1[(part == 3) & (uv1[:, 1] > 3.5), 0] - 3) * 1000), size["lips"][0], atol=1e-3)
        assert set(np.unique(uv1[part == 3, 1])) == set(range(12 if size["lips"] else 4))
        for a in range(4):                                           # an arm's columns as columns() has them, the keel one of them; its second lips from root to hem
            assert np.allclose(np.unique(uv0[(part == 3) & (uv1[:, 1] == a), 1]), columns(size["arms"][1]), atol=1e-6) and 0.5 in uv0[(part == 3) & (uv1[:, 1] == a), 1]
            for b in ((a + 4, a + 8) if size["lips"] else ()):
                assert np.allclose(np.unique(uv0[(part == 3) & (uv1[:, 1] == b), 1]), np.arange(size["lips"][1] + 1) / size["lips"][1], atol=1e-6)
        # nothing the engine would merge: no two corners at one place with the same coordinates and the same normal
        key = np.c_[np.round(p / 2e-7), np.round(np.c_[uv0, uv1] * 65536)]
        assert np.unique(key, axis=0).shape[0] == len(p), name
        print(f"{name}: {len(f)} triangles, {len(p)} points, smallest {area.min() * 1e6:.4f} mm2, a thread stands for {many.round(2).tolist()}; by part",
              {int(k): int((part[f[:, 0]] == k).sum()) for k in np.unique(part)})
    if WORK:
        return
    m = read("SM_JellySpecks")
    wide, first, rows = SPECKS
    assert len(m["faces"]) == 2 * wide * rows and np.unique(m["uv1"], axis=0).shape[0] == wide * rows
    assert m["uv1"].min(0).tolist() == [0, first] and m["uv1"].max(0).tolist() == [wide - 1, first + rows - 1] and set(np.unique(m["uv0"])) == {0, 1}
    p, f = m["points"].astype(float), m["faces"]
    assert (np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])[:, 2] > 1e-7).all()
    print(f"SM_JellySpecks: {len(f)} triangles")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n, do in (("mesh", mesh), ("spec", spec), ("check", check)):
        if n in (sys.argv[1:] or ["mesh", "spec", "check"]):
            do()

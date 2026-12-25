# Light and tone, HDR: the open ocean keeps its sun patches (25 Dec, 04:45 to 06:35)

The question (the reef's lead, on `README.md` beside this note): the proposed exposure -0.75 also takes 0.75 stop off the HDR highlights. Keep the SDR
gains, and keep the open ocean's sun patches at about 2.5 to 3 times SDR white. This note covers the open ocean only (`aq_open_ocean`, `aq_open_water`),
both Lab windows (devtest-l, devtest-r), the 90-degree view, pose `b`. **Nothing here is live.** Not edited: `README.md` and the two patches.

## The answer

- **Route (b) wins: keep the proposal (exposure -0.75, bloom threshold 1, local exposure 1.5) and make the window in the surface 2.5 times brighter.**
  The window is what is seen through the surface from below (the sky and the sun's disc): `over` and `disc` in `open_water_surface.hlsl`. Nothing else changes.
- With it, the brightest point is **2.63 x SDR white (left) and 2.80 x (right)**, against 1.96 and 2.19 today and 1.35 and 1.54 with the proposal as it stands.
- The SDR picture keeps every gain the proposal measured. The middle water stays 0,101,115, the school stays 0.37 of the water beside it, and the darkest 1% does not move.
  Range and local contrast go up a little, from the brighter surface. Every window passes the check, the top halves too.
- By eye, SDR changes very little: the bright patches in the surface are a little whiter and a little larger. Nothing is blown, there are no halos,
  and the water, the school and the shark are the same pixels as in the proposal. In HDR the surface comes back to life.
- **No `Film*` change and nothing for `grade.py`.**
- **Route (a), today's exposure with the water's own light lower, cannot reach the number in this frame.** Even today's still only reaches 1.96 and 2.19.
  The surface is the only place the light over 2 comes from, so every route has to raise it. Route (a) as tried: below.

## How "times white" is measured (the lead's figure reproduced)

- The lead's 582 nits is `grade.py`'s `peak`: the largest MaxRGB in display light of one frame of the HDR picture (white 203, knee 0.6, peak 1000),
  and the largest of the 840 frames of the lead's ocean clip (`renders/unreal/hdr_film`, north-screen, the recorded world).
- Reproduced here from frame 785's EXR with `grade.py` itself: **581.6 nits = 2.865 x white.** At that pixel the scene-linear light before the curve is 6.29.
- The lead's clip, 29 frames (every 30th, and 785), the same statistic:

| exposure | brightest frame | 90th percentile frame | median frame |
|---|---|---|---|
| 0 (today) | 2.87 | 2.58 | 2.25 |
| -0.25 | 2.61 | 2.31 | 1.99 |
| -0.5 | 2.34 | 2.06 | 1.75 |
| -0.75 (proposal) | 2.09 | 1.81 | 1.52 |

- So "2.9" is the clip's brightest frame. A single still at today's exposure is a typical frame: 1.96 (left) and 2.19 (right).
- Figures below: **peak** = the same statistic on one still. Also given: the largest 5x5 box mean (box5; no more than 0.01 below the peak, so no single stray pixel),
  the 99.9th percentile of the top half (the surface), and the scene-linear light before the curve.
- The HDR curve: a grey scene light of 3.0 gives 2.0 x white, 4.2 gives 2.5 x, 5.8 gives 3.0 x. In SDR the same lights are 0.92, 0.95 and 0.97: SDR squeezes them all into its last few codes.

## The stills

One queue job per set, so no before/after pair straddles a build import. Jobs:
- `25-050558-open-ocean`: the left window's whole set and the right's "today". It then failed on a WSL socket error (`accept4 failed 110`) at the right's proposal.
- `25-051938-open-ocean`: the right window's whole set again (`lh_ocean_r2_*`).
- `25-054713-open-ocean`: route (a), left. A first try, `25-052455`, stopped before its still: a fresh copy of a volume material is compiled once before its blend mode is set.

Settings as baseline.md: quality laptop, 2560x1440, all lines, FXAA, sharpen 0.6, the scene's own level step, pose `b`, 9,000 sardines, 5 drawn for each.
Post values went in through `aquarium/tools/look_tone_hook.py` (each report read back: -0.75, threshold 1, detail 1.5). The light part's light went in through its `light_try.py`
(lower half black, bounce 0.5), as in the README's "after".
The surface trial is a copy of the scene's own surface material in `/Game/Aquarium/OpenOcean/Trial/LookHdr`, built by the scene's own code with the window multiplied.
It was put on the level's `surface` actor in memory after the level step, and the scene's own was put back after the still. The trial folder is left in place
(a delete in the shared session could raise a dialog); nothing live reads it. Nothing was saved over a scene asset, and nothing was published.

Every still has its scene-linear EXR (`<name>/0000.exr`, MRQ `disable_tone_curve`). SDR and HDR are both worked out from it with `grade.py`'s curve:
the tone part checked that copy against the engine's own PNG of this window (1.0 code apart). Stills and EXR: `C:\Users\Greg\sm-aquarium\renders\unreal\`.
- **Controls:**
  - `lh_ocean_l_today` repeats the tone part's `look_tone_ocean_l_e0` to the digit (1.96, 5.01 / 0.479 / 0.0241), and `lh_ocean_r_today` and `lh_ocean_r2_today` repeat each other (2.19).
  - `lh_ocean_l_w100` (the trial copy, gain 1) is the proposal to the digit, so the copy is the scene's own material.

### HDR: the brightest point, x SDR white

| window | still | exposure | window gain | peak | box5 | top half p99.9 | scene-linear max | share of frame over white |
|---|---|---|---|---|---|---|---|---|
| left | `lh_ocean_l_today` | 0 | 1 | 1.96 | 1.96 | 1.72 | 3.50 | 1.07% |
| left | `lh_ocean_l_prop` | -0.75 | 1 | 1.35 | 1.35 | 1.14 | 2.21 | 0.19% |
| left | `lh_ocean_l_w168` | -0.75 | 1.68 | 1.99 | 1.99 | 1.71 | 3.55 | 0.89% |
| left | **`lh_ocean_l_w250`** | **-0.75** | **2.5** | **2.63** | **2.63** | **2.27** | **5.46** | **1.47%** |
| left | `lh_ocean_l_w350` | -0.75 | 3.5 | 3.12 | 3.12 | 2.75 | 7.62 | 2.13% |
| left | `lh_ocean_l_sun300` | -0.75 | disc x3 only | 2.33 | 2.28 | 1.93 | 4.40 | 1.09% |
| left | `lh_ocean_l_w250`, offline +0.25 | -0.5 | 2.5 | 2.89 | | 2.54 | 6.49 | |
| right | `lh_ocean_r2_today` | 0 | 1 | 2.19 | 2.18 | 1.88 | 4.07 | 1.34% |
| right | `lh_ocean_r2_prop` | -0.75 | 1 | 1.54 | 1.53 | 1.26 | 2.56 | 0.35% |
| right | `lh_ocean_r2_w168` | -0.75 | 1.68 | 2.27 | 2.25 | 1.91 | 4.26 | 1.13% |
| right | **`lh_ocean_r2_w250`** | **-0.75** | **2.5** | **2.80** | **2.79** | **2.44** | **6.05** | **1.82%** |
| right | `lh_ocean_r2_w350` | -0.75 | 3.5 | 3.28 | 3.26 | 2.94 | 8.45 | 2.45% |
| right | `lh_ocean_r2_w250`, offline +0.25 | -0.5 | 2.5 | 3.05 | | 2.70 | 7.20 | |

- Gain 1.68 (0.75 stop) gives today's HDR back exactly (1.99 against 1.96; 2.27 against 2.19). Gain 2.5 puts a typical still at 2.6 to 2.8.
- The sun's disc alone (x3) is not enough: most of the light over 2 is the sky seen through the window, not the disc.
- **The lead's clip with the choice: worked out, not measured.** Its brightest pixels are window pixels. At -0.75 with x2.5 their light is 6.29 x 0.59 x 2.5 = 9.4,
  which puts the brightest frame at about 3.4 x white (about 690 nits) and a median frame near 2.8.
  If the lead wants the clip exactly as today (2.87 at its brightest), gain 1.68 does that, and the stills then sit at 2.0 to 2.3.

### SDR: 1-99 stops / local / darkest 1% (the platform check: >= 3.5, >= 0.45, < 0.06)

| window | today | proposal (first run) | **proposal + window x2.5** | x1.68 | x3.5 |
|---|---|---|---|---|---|
| left, whole | 5.01 / 0.479 / 0.0241 | 6.16 / 0.638 / 0.0089 | **6.52 / 0.691 / 0.0089** | 6.39 / 0.668 / 0.0089 | 6.61 / 0.711 / 0.0089 |
| left, top half | 2.60 / 0.419 / 0.138 (fails) | 3.70 / 0.614 / 0.0555 | **3.99 / 0.717 / 0.0555** | 3.88 / 0.673 / 0.0555 | 4.05 / 0.751 / 0.0555 |
| right, whole | 5.05 / 0.513 / 0.0241 | 6.31 / 0.675 / 0.0085 | **6.65 / 0.729 / 0.0085** | 6.53 / 0.706 / 0.0085 | 6.73 / 0.749 / 0.0085 |
| right, top half | 3.13 / 0.458 / 0.097 (fails) | 4.29 / 0.658 / 0.0381 | **4.56 / 0.759 / 0.0381** | 4.47 / 0.717 / 0.0381 | 4.62 / 0.792 / 0.0381 |
| left, middle sRGB | 0,143,156 | 0,101,115 | **0,101,115** | 0,101,115 | 0,101,116 |
| left, school core / water beside it | 0.438 | 0.375 | **0.374** | 0.374 | 0.374 |
| left, low school / low water | 0.386 | 0.364 | **0.364** | 0.364 | 0.364 |

The proposal's figures here match the README's (6.15 / 0.63 / 0.0089 and 6.31 / 0.67 / 0.0085) within 0.01 stop. Patches: the light part's places (`look-real/light/measure.py`).

### By eye

Sheets (scratch): `/tmp/claude-1000/s/881950641706/scratchpad/look-hdr/ocean/sheet_l.jpg`, `sheet_r.jpg` (today, proposal, x2.5, x3.5), `crop_top_l.jpg`
(the surface at full size, proposal above, x2.5 below).
- **Proposal against today:** a deeper teal; the school is darker than the water and stands out; the shafts read. As the first run said.
- **x2.5:** the same picture; only the bright patches in the surface are whiter and a little larger. It looks like a sunlit surface seen from below, not processed.
  The bloom (threshold 1) round the brighter patches cannot be seen.
- **x3.5:** more of the surface goes to flat white patches in SDR. Not wrong, but heavier than needed; x2.5 already meets the number.
- **x1.68:** hard to tell from x2.5 in SDR; it only gives today's HDR back.

## Route (a): today's exposure, the water's own light lower (left window, `25-054713-open-ocean`)

For the open ocean, "darker shadows, undersides, fill" are not levers. The light part showed that the sky light, the fill and the bounce move nothing
(its fish are unlit: their light is worked out from the water's numbers in their own shader). What makes the water bright is its own light:
`haze` in the water volume, the endless backdrop and the surface's mirror, and the sun's scattering in the fog. So route (a) here means turning those down
and leaving the window and the light from above alone. The trial copies of the water volume, the backdrop, the surface and the sardine
were built with `haze.level` and `haze.glow` x0.6 (-0.74 stop), and the sun's `volumetric_scattering_intensity` x0.6 (or x1).
Exposure 0, bloom threshold 1, local exposure 1.5.

| still | haze / sun scattering | exposure | HDR peak (box5) | SDR whole | SDR top half | middle sRGB | school core / water, low / low |
|---|---|---|---|---|---|---|---|
| `lh_ocean_la_today` (control) | 1 / 1 | 0 | 1.96 (1.96) | 5.01 / 0.479 / 0.0241 | 2.60 / 0.419 / 0.138 | 0,143,156 | 0.438, 0.386 |
| **`lh_ocean_la_h60s60`** | **0.6 / 0.6** | **0** | **2.00 (2.00)** | **6.23 / 0.704 / 0.0100** | **3.80 / 0.680 / 0.0589** | **0,103,119** | **0.395, 0.379** |
| `lh_ocean_la_h60s100` | 0.6 / 1 | 0 | 2.02 (2.01) | 5.87 / 0.644 / 0.0130 | 3.48 / 0.605 / 0.0738 (fails) | 0,116,130 | 0.392, 0.424 |
| `lh_ocean_la_h60s60`, offline -0.25 | 0.6 / 0.6 | -0.25 | 1.76 | 6.58 / 0.741 / 0.0074 | 4.11 / 0.736 / 0.0455 | 0,92,106 | 0.383, 0.366 |
| for comparison: route (b) x1.68 | 1 / 1 | -0.75 | 1.99 | 6.39 / 0.668 / 0.0089 | 3.88 / 0.673 / 0.0555 | 0,101,115 | 0.374, 0.364 |
| for comparison: **route (b) x2.5 (the choice)** | 1 / 1 | -0.75 | **2.63** | 6.52 / 0.691 / 0.0089 | 3.99 / 0.717 / 0.0555 | 0,101,115 | 0.374, 0.364 |

- **Route (a) keeps today's headroom (2.00) and nearly all of the SDR gain.** It is almost the same picture as route (b) at x1.68, as it must be: turning down
  everything but the window is the same as turning everything down by exposure and the window back up. The difference is what is left out of the darkening.
  Here the school keeps its light from above (the `Window` and `room` terms), so it reads **lighter and more silvery**, and stands a little less apart from the water
  (0.395 against 0.375; today 0.438). The top half's darkest 1% only just passes (0.0589).
- **Most of the water's light is the sun's scattering in the fog**: with the haze alone at 0.6 the water stays milky (middle 0,116,130) and the top half fails.
- **Route (a) does not reach 2.5.** Its brightest point is today's, because the window is today's. To get there it would need the window raised as well (about x1.5).
  At that point it is route (b) with three more numbers changed (haze level, glow, sun scattering) and an exposure of the open ocean's own (0 instead of the shared -0.75).
- **By eye, neither looks worse.** Route (b) keeps the darker school that the first run judged more real, and it is one shared exposure and one surface number. It is kept.
  Route (a)'s livelier school is a matter of taste for the open ocean's owner, not of headroom.
- Sheet (scratch): `sheet_routes_l.jpg` (the proposal, x2.5, route (a) 0.6/0.6, route (a) 0.6/1).

## The change (proposed, not applied)

**Platform, for the reef's lead (it touches `aq_open_water`, which kelp and the penguins share; the default 1 leaves them as they are):**

```diff
--- a/aquarium/unreal/Python/aq_open_water.py
+++ b/aquarium/unreal/Python/aq_open_water.py
@@ DEFAULTS
-    "above": {"horizon": [0.23, 0.32, 0.37], "zenith": [2.0, 2.75, 3.2], "sun": 1.7},
+    "above": {"horizon": [0.23, 0.32, 0.37], "zenith": [2.0, 2.75, 3.2], "sun": 1.7, "window": 1.0},
@@ numbers()
-        "HORIZON": w["above"]["horizon"], "ZENITH": w["above"]["zenith"], "SUN": float(w["above"]["sun"]),
+        "HORIZON": w["above"]["horizon"], "ZENITH": w["above"]["zenith"], "SUN": float(w["above"]["sun"]), "WINDOW": float(w["above"]["window"]),
--- a/aquarium/unreal/Shaders/open_water_surface.hlsl
+++ b/aquarium/unreal/Shaders/open_water_surface.hlsl
-float3 over = ow.above(tr, p) * Sky.rgb * Sky.w;
+float3 over = ow.above(tr, p) * Sky.rgb * Sky.w * @OW_WINDOW@;      // above.window: the sky seen through the window only, not the light it sends down (ZENITH lights the fish too)
--- a/aquarium/handover/platform/open-water.md
+++ b/aquarium/handover/platform/open-water.md
-| `above` | `horizon`, `zenith`: the sky through the surface; `sun`: the disc |
+| `above` | `horizon`, `zenith`: the sky through the surface; `sun`: the disc; `window`: times what is seen through the surface only (`zenith` also lights what swims) |
```

**The open ocean's own (`aquarium/scene/open-ocean.json`, `water.above`):**

```diff
-   "sun": 3.5
+   "sun": 8.75,
+   "window": 2.5
```

- Why a new number and not `zenith`: `zenith` also lights the school (`Window` in `open_ocean_fish_water.hlsl`, `ow.room`, `ow.around`), so raising it brightens the fish. `horizon` and `sun` act only in the surface.
- `sun` x2.5 and `window` 2.5 together are exactly the trial (`ocean_try.window(2.5)`: `above()` x2.5, disc x2.5; foam takes `over`, so it rises too, as in the trial).
- The exposure stays the shared `aq_quality.EXPOSURE` -0.75; the open ocean needs none of its own.
- `aquarium/tools/open_water.py` builds from the same shader text and `numbers()`, so it takes `window` with no change.
- `scene/open-water.json`'s `open-ocean` block (the source scenes copy) could take the same two numbers. That is for its owner, and it is not needed for the scene.
- Goes live with the open ocean's materials step, its live level, and a publish (the lead's). Cost: one multiply.

## Not measured

- The lead's clip with the change (only worked out, above), and anything on the live stream or the TVs.
- Live, `Sky` comes from the plug-in (the hour's light); the stills use 1.
- Moving pictures: the window patches move with the waves. A brighter window was not looked at in motion.
- Kelp and the penguins: the default `window` 1 changes nothing for them in theory. Not drawn.
- The RTX 4060.

## How to repeat

Scratch, `/tmp/claude-1000/s/881950641706/scratchpad/look-hdr/ocean/`:
- `ocean_try.py`: the trial copies, run in the job's level call. `window(gain, sun)`, `back()`, `water(haze, scatter)`, `back_water()`.
- `add_job.py`, `add_job_a.py`: the jobs.
- `meas.py`: the figures from each EXR.
- `ohm.py`, `clip.py`: the lead's figure and the clip table.
- `left.jsonl`, `right.jsonl`, `routea.jsonl`, `left_off.jsonl`: the raw figures.

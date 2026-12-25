# HDR headroom beside the look: the big tank and the jellies (25 Dec, 04:45 to 06:30)

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
The reef's lead (owns HDR): the look proposal (`README.md` beside this note) lowers exposure, and exposure is shared by SDR and HDR. Asked: a version whose
sun patches stay at about 2.5 to 3 times SDR white, with the number for each scene. This note is the big tank's and the jellies' part.
**Nothing here is live.** Nothing was saved, published or restarted. README.md and the patches are left to the combine stage.

## The answer

- **Big tank: the exposure is not what limits HDR here; the surface's own light is.** Its surface patches measure 1.49 times white today and 1.01 with
  the proposal (-0.75). No exposure gets them to 2.5: even today's exposure gives 1.5. The README's "668 nits" for the big tank is one glinting pixel
  (3.34 times white); as a patch the surface sits at SDR white.
- **Kept for the big tank: the proposal as it is (shared -0.75, BOUNCE 0.5, sky light's lower half at sand), plus a brighter surface.**
  In `bigtank_surface.hlsl` only the sharp patches go up, four times, and a little whiter: the lamps through a leaning ripple (`3.4 * through`) and Snell's
  window (`3.0 * window`). The dim glow between them and the dark mirror stay as they are. Right window: surface **2.48 times white** (p99.9 2.42), SDR
  5.46 / 0.62 / 0.019 (proposal 4.91 / 0.53 / 0.019, today 3.58 / 0.38 / 0.062). Left window: surface **2.44 times white** (p99.9 2.40), SDR 6.48 / 0.79 / 0.0091 (proposal 5.91 / 0.71 / 0.009, today 4.49 / 0.54 / 0.032). By eye it keeps the proposal's deep navy and
  modelled belly, and the surface becomes a lively sunlit one with dark water between its patches. The diff is below, for the big tank's lead.
- **Why not more:** 2.48 is the low end of the lead's 2.5 to 3. At 4 the patches are already large and white in SDR; 3 times white would need about 5 (extrapolated, not rendered),
  and raising the whole of `lit` instead (or offline past 3.5) put a milky haze over the middle of the surface.
- **Route (a)** (exposure back to -0.25, the fill down to 0.6 instead): the water stays milkier and the manta's belly paler. It needs the brighter surface as well, so it gains nothing. Dropped.
- **No `Film*` change.** Nothing goes to `grade.py` from the big tank.
- **Jellies: no headroom at all, and the shared -0.75 never reaches them.** Their picture is graded and clipped at 1 in their own post material before
  bloom, with the engine's curve off. They peak at 1.01 times white (left) and 0.96 (right).
  **For the lead (HDR pass):** run through `grade.py`'s film curve as it stands, the jellies would be tone-mapped a second time: peak 0.78 times white,
  and the SDR-equivalent picture crushes (13.8 stops, darkest 1% 0.0000). The pass must leave a view whose `tone_curve_amount` is 0 as it is (its sRGB light at 203 nits).

## How headroom was measured (the lead's own figure first)

- **The lead's 2.9:** `grade.py` on the lead's open-ocean clip (`renders/unreal/hdr_film`, 840 EXR) gives a highest single pixel of 581.6 nits on frame 785,
  2.86 times white. That frame alone, through my script with `grade.py`'s `Grade` (white 203, peak 1000, knee 0.6): 581.6 nits, 2.86; max of a 9 px box mean 2.84;
  p99.9 2.31. The scene light (MaxRGB, before the curve) there is 6.29. Over the 840 frames the median of each frame's peak is 450 nits (2.2 times white).
  So "times white" here is **HDR display light** (MaxRGB nits after `grade.py`'s HDR curve) over 203 nits, as in `grade.py`'s `nits`.
- **On a grey patch**, `grade.py`'s HDR curve gives 2.5 times white at scene light 4.2, and 3.0 at 5.8 (SDR shows those as 0.94 and 0.97 of white).
  Exposure -0.75 multiplies scene light by 0.59.
- **A coloured patch gets less.** `grade.py` raises the SDR colour by the ratio of the two luminances, so a saturated blue patch gains less than a grey one.
  Big tank surface at scene light 5.5: 1.99 times white, not 2.9.
- **The statistic in every table:** max of a 9x9 px box mean of the HDR MaxRGB (nits) over the top 30% of the window (the surface band), over 203. p99.9 of
  the same band beside it; the single brightest pixel only where said.
- **SDR figures:** `look_contrast` (1-99 stops / local / darkest 1%) on the engine's curve applied offline to the same EXR (`look_tone_sweep`'s path).
  **Trap:** a still made with the hook's `exr=True` writes its PNG without the film curve as well. Its PNG is not the SDR picture: the first run's
  `lr_bigtank_r_after_x/0000.png` measures 3.98 / 0.42 / 0.039, its twin without EXR `lr_bigtank_r_after` 4.91 / 0.53 / 0.0193, and the offline curve on the EXR 4.91 / 0.53 / 0.0194.
  (The jellies are not affected: their curve is off anyway, and their PNGs match the baseline.)
- Script: `/tmp/claude-1000/s/881950641706/scratchpad/look-hdr/hdrm.py` (scratch), run through `builder_cpu.sh`.

## Big tank

How: two queue jobs on the P4000 (`25-045902-big-tank`, `25-051118-big-tank`), each with its own "today" and "proposal" so no pair straddles an import. Pose `sweep`
(the manta at the glass on the left window, no animal on the right), 2560x1440, half the lines, `bigtank_still --steps level,still` (it saves its posed
level and then the empty live one again, as always). Post values and the sky light's lower half by the hook into the PIE world. **The brighter surface:** an
unsaved copy of `M_BigTankSurface` made in the transient package, whose `lit` is times a parameter K, put on the surface only in the world Movie Render Queue draws
(hook copy: `scratchpad/look-hdr/hook_hdr.py`, `make_surface`). Control: the copy at K 1 gives the proposal's still to the digit (4.91 / 0.53 / 0.0193).

Right window (no animal). Whole window; band = 20 to 80% down.

| still | exposure | SDR whole | SDR band | middle sRGB | surface, times white (9 px / p99.9) | scene light there | meets |
|---|---|---|---|---|---|---|---|
| today | 0 | 3.58 / 0.38 / 0.0615 | 2.62 / 0.25 / 0.069 | 21,124,199 | 1.49 / 1.46 | 3.86 | no (local, darkest) |
| proposal | -0.75 | 4.91 / 0.53 / 0.0194 | 3.48 / 0.34 / 0.022 | 0,79,153 | **1.01** / 0.99 | 2.26 | yes |
| proposal, offline at -0.25 | -0.25 | 4.35 / 0.48 / 0.033 | 3.23 / 0.32 / 0.038 | | 1.29 / 1.26 | 3.20 | yes |
| proposal, offline at 0 | 0 | 4.06 / 0.45 / 0.044 | 3.05 / 0.31 / 0.050 | | 1.48 / 1.44 | 3.81 | yes, only just |
| (b) surface `lit` x2.0 | -0.75 | 5.27 / 0.56 / 0.0192 | 3.90 / 0.37 / 0.022 | 0,79,153 | 1.63 / 1.59 | 4.27 | yes |
| (b) surface `lit` x2.6 | -0.75 | 5.37 / 0.57 / 0.0192 | 4.10 / 0.38 / 0.022 | 0,79,153 | 1.99 / 1.93 | 5.51 | yes |
| (b) x3.5, offline | -0.75 | 5.46 / 0.58 / 0.0192 | 4.32 / 0.40 / 0.022 | | 2.40 / 2.34 | | yes |
| (b) x4.5, offline | -0.75 | 5.52 / 0.59 / 0.0192 | 4.49 / 0.41 / 0.022 | | 2.77 / 2.70 | | yes |
| (a) fill 0.6, `lit` x1.4 | -0.25 | 4.71 / 0.51 / 0.0287 | 3.53 / 0.34 / 0.033 | 0,98,172 | 1.65 / 1.60 | 4.33 | yes |
| (a) `lit` x2.6, offline | -0.25 | 4.90 / 0.53 / 0.0285 | 3.88 / 0.36 / 0.033 | | 2.48 / 2.42 | | yes |

Left window (manta at the glass). Band here = 20 to 80% down, full width (in the second job's table: the right half, as in baseline.md).

| still | exposure | SDR whole | SDR band | middle sRGB | surface, times white (9 px / p99.9) | meets |
|---|---|---|---|---|---|---|
| today | 0 | 4.49 / 0.54 / 0.0316 | 4.06 / 0.49 / 0.037 | 33,117,180 | 1.43 / 1.41 | yes |
| proposal | -0.75 | 5.92 / 0.71 / 0.0090 | 5.27 / 0.63 / 0.011 | 9,66,125 | **0.97** / 0.96 | yes |
| proposal, offline at 0 | 0 | 5.07 / 0.63 / 0.0207 | 4.60 / 0.57 / 0.024 | | 1.41 / 1.39 | yes |
| (b) `lit` x2.0 | -0.75 | 6.26 / 0.75 / 0.0091 | 5.36 / 0.65 / 0.011 | 9,66,125 | 1.60 / 1.57 | yes |
| (b) `lit` x2.6 | -0.75 | 6.38 / 0.76 / 0.0091 | 5.40 / 0.66 / 0.011 | 9,66,125 | 1.94 / 1.90 | yes |
| (b) x3.5, offline | -0.75 | 6.48 / 0.77 / 0.0091 | 5.46 / 0.67 / 0.011 | | 2.36 / 2.32 | yes |
| (b) x4.5, offline | -0.75 | 6.54 / 0.78 / 0.0092 | 5.53 / 0.68 / 0.011 | | 2.73 / 2.69 | yes |
| (a) fill 0.6, `lit` x1.4 | -0.25 | 5.82 / 0.72 / 0.0125 | 5.25 / 0.65 / 0.014 | 9,76,144 | 1.60 / 1.57 | yes |
| (a) `lit` x2.6, offline | -0.25 | 6.03 / 0.75 / 0.0126 | 5.34 / 0.67 / 0.014 | | 2.44 / 2.40 | yes |

"Offline" rows: exposure is a plain gain on the EXR; a larger K is the proposal plus (K - 1) times the surface's own part, (K2.6 - proposal) / 1.6. That method
predicts the engine's K 2.0 to 0.02 (right 1.65 against 1.63, SDR 5.26 / 0.56 against 5.27 / 0.56; left 1.60 against 1.60). It leaves out how bloom grows with K, so it is
a little kind to the SDR look at K 3.5 and over.

**Second job: only the sharp patches.** A second unsaved copy (`make_surface("sharp")`): the lamps through a leaning ripple and Snell's window times K, their colour
moved towards (0.80, 0.95, 1.0) by W; the dim glow (`0.9 * glow`, `0.6 * through * dim`) and the mirror as they are. Its control at K 1, W 0 again matches the proposal to the digit.
Its "today" and "proposal" repeat the first job's to the digit, so nothing changed in the scene between the two jobs.

| still | exposure | right: SDR whole; band 20-80% down | right: surface (9 px / p99.9) | left: SDR whole; band right half 20-80% down | left: surface (9 px / p99.9) |
|---|---|---|---|---|---|
| today | 0 | 3.58 / 0.38 / 0.0615; 2.62 / 0.25 | 1.49 / 1.46 | 4.49 / 0.54 / 0.0316; 4.88 / 0.48 | 1.43 / 1.41 |
| proposal | -0.75 | 4.91 / 0.53 / 0.0193; 3.48 / 0.34 | 1.01 / 0.99 | 5.91 / 0.71 / 0.0090; 6.46 / 0.64 | 0.97 / 0.96 |
| sharp x3 | -0.75 | 5.37 / 0.59 / 0.0192; 4.01 / 0.38 | 1.99 / 1.94 | 6.35 / 0.76 / 0.0091; 6.49 / 0.67 | 1.96 / 1.92 |
| sharp x3, W 0.5 | -0.75 | 5.39 / 0.60 / 0.0193; 4.13 / 0.39 | 2.09 / 2.03 | 6.38 / 0.77 / 0.0091; 6.51 / 0.67 | 2.05 / 2.01 |
| **sharp x4, W 0.5 (kept)** | **-0.75** | **5.46 / 0.62 / 0.0194; 4.32 / 0.40** | **2.48 / 2.42** | **6.48 / 0.79 / 0.0091; 6.54 / 0.68** | **2.44 / 2.40** |
| (a) fill 0.6, sharp x2, W 0.5 | -0.25 | 4.82 / 0.53 / 0.0286; 3.71 / 0.36 | 2.07 / 2.02 | 5.92 / 0.74 / 0.0126; 6.25 / 0.66 | 2.02 / 1.98 |

- Sharp patches only are cleaner than the whole of `lit`: at the same 1.99 times white (`lit` x2.6 against sharp x3) the local contrast is 0.59 against 0.57,
  and the gaps between the patches stay dark, with no haze.
- Whitening (W 0.5) adds only 0.1 times white: the patches' blue channel is already at its top, and `grade.py` raises by luminance. It also looks more like a lamp's glint, so it is kept.
- Route (a) again: at -0.25 with the fill at 0.6 the water is lighter (middle sRGB 0,98,172 against 0,79,153), and the surface still needs more than x2 to reach 2.5.

By eye (sheets in `/tmp/claude-1000/s/881950641706/scratchpad/look-hdr/`: `sheet_bt_r.jpg`, `sheet_bt_r_top.jpg`, `sheet_bt_l.jpg`, `sheet2_r_top.jpg`, `sheet2_r_full.jpg`):
- **Today:** pale milky blue; the manta's belly glows paler than the water.
- **Proposal:** deep navy and a modelled belly, but the surface goes dull and grey: it looks like a ceiling, not light.
- **`lit` x2.6 at -0.75:** the same deep water and belly, and a lively bright surface over them. The best of the first job; a faint haze in the middle of the surface.
- **Sharp patches x4, W 0.5 at -0.75 (second job, kept):** the same deep water and belly; crisp, larger white patches with dark water between them, no haze. A sunlit surface, strong but not processed (`sheet2_r_top.jpg`, `sheet2_r_full.jpg`).
- **`lit` x3.5 and x4.5 (offline):** the patches merge into white blotches, and a milky haze (the surface's bloom and its brighter dim glow) spreads over the middle. Overdone in SDR.
- **Route (a) at -0.25:** between today and the proposal: the water milkier and the belly paler than the proposal. Its surface needs `lit` x2.6 as well to reach 2.5.
  It looks no better than (b) and gives back part of the depth, so (b).

## Jellies

How: one queue job (`25-045737-jellies`), both windows, the still's 24 animals as in the baseline, with the hook's EXR. Nothing set: the jellies' proposal is no change
(README: local exposure dropped, no tone). Their PNGs match the baseline to the digit (left 7.29 / 0.97 / 0.0018, right 6.94 / 1.05 / 0.0018), and so does the EXR through no curve.

| window | SDR (1-99 / local / darkest 1%) | brightest, times white (9 px / p99.9 / one pixel) | share of the picture over 1 | through `grade.py` as it is | at -0.75, if it reached them |
|---|---|---|---|---|---|
| left | 7.29 / 0.97 / 0.0018 | 1.01 / 0.96 / 1.01 | 0.03% | peak 0.78; 13.77 / 1.57 / 0.0000 | 0.60; 7.42 / 0.97 / 0.0010 |
| right | 6.94 / 1.05 / 0.0018 | 0.96 / 0.91 / 1.01 | 0.01% | peak 0.78; 13.35 / 1.72 / 0.0000 | 0.60; 7.07 / 1.05 / 0.0010 |

What headroom means for a scene without sun:
- Its bright parts are its own glow: the bells' rims and the gonads, lit against black. In HDR that is the best case there is: light over a real black.
- **But there is nothing above white to open today.** `aq_jellies.post` turns the engine's curve off. Their own grade (`jellies_grade.hlsl`, a post material before bloom)
  rolls the light off with `1 - exp` and ends in `saturate`, so the picture HDR takes is already SDR, clipped at 1, plus a little bloom.
- To have HDR glow, the jellies' grade would need an HDR form: below a knee as today, above it the light of the bell rims kept and not rolled off. That is a change to
  `jellies_grade.hlsl` and to the HDR pass, for the jellies' owner and the lead. **Not tried, not measured.** How bright the rims are before their grade was not measured
  either (the EXR is after it). By the grade's formula, an output of 0.99 of white needs an input of about 3.
- **-0.75 costs them nothing:** they make their own post volume (bias 0, curve off), and `aq_scene` adds the shared one only to a level that has none. If it ever
  reached them, it would be a plain 0.75 stop darker in SDR and HDR alike (0.60 times white).

## The big tank's change (for its lead; on top of `look-real-scenes.patch`)

The shared -0.75, `BOUNCE` 0.5 and `aq_level.below` stay exactly as the README proposes. Added: the surface's sharp patches four times as bright, and a
little whiter. One line of `aquarium/unreal/Shaders/bigtank_surface.hlsl` (then `bigtank_still --steps materials --only surface` and the level, as always):

```diff
-float3 lit = lerp(float3(0.20, 0.62, 1.0), float3(0.42, 0.86, 1.0), zone) * ((lamps * (0.9 * glow + 3.4 * through) + 0.6 * through * dim + 3.0 * window) * keep);
+// the lamps through a leaning ripple and Snell's window are light over white: four times what they were and a little whiter, so that HDR has a surface
+// to open (2.5 times SDR white at the shared exposure -0.75; platform/look/hdr-big-tank-jellies.md). The dim glow between them stays as it was
+float3 tint = lerp(float3(0.20, 0.62, 1.0), float3(0.42, 0.86, 1.0), zone);
+float3 hot = lerp(tint, float3(0.80, 0.95, 1.0), 0.5);
+float3 lit = (tint * (lamps * 0.9 * glow + 0.6 * through * dim) + hot * 4.0 * (lamps * 3.4 * through + 3.0 * window)) * keep;
```

Measured in the engine with exactly this expression (the unsaved copy at K 4, W 0.5), not with the shader file changed. Not tried in motion.

## For the lead (HDR)

- Big tank: no `Film*` change. Its HDR is limited by its surface's own light, not by exposure: today 1.49 times white, at -0.75 1.01, with the brighter sharp patches 2.48.
  Without the surface change the big tank has little HDR at any exposure.
- Jellies: the HDR pass must leave a view with `tone_curve_amount` 0 untouched (its light as SDR at 203 nits), or the jellies crush.
- Measuring: a saturated highlight gains less than a grey one in `grade.py` (light by luminance). The big tank's blue patches at scene light 5.5 reach 1.99 times white.

## Stills and EXRs

`C:\Users\Greg\sm-aquarium\renders\unreal\` (each folder `0000.exr` and `0000.png`; the PNG has no film curve, see the trap above):
- `hdr_bt_{r,l}_{today,prop,k20,k26,a14}`, `hdr_bt_r_k10` (job `25-045902-big-tank`)
- `hdr2_bt_{r,l}_{today,prop,sh30,sh30w5,sh40w5,ash20w5}`, `hdr2_bt_r_sh10` (job `25-051118-big-tank`)
- `hdr_jel_{l,r}_today` (job `25-045737-jellies`)

Hook reports: `scratchpad/look-hdr/out/*.json`. SDR renderings of the EXRs (the engine's curve, offline): `scratchpad/look-hdr/png/`. Scratch is not kept; the EXRs are.

## Not measured

- Anything moving: the surface's patches flicker as they move, and brighter patches may shimmer more. No clip was made.
- The surface brightness on the live stream, HEVC, the TVs, any HDR screen.
- The cost of a brighter surface on either card (the same shader with other constants; none is expected).
- How bloom grows past K 2.6 in the engine (the offline rows leave it out).
- The jellies' light before their own grade, and any HDR form of it.

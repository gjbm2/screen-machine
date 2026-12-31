# Light and tone: the three parts put together, and HDR headroom (25 Dec)

**Status: FINAL for every live window measured (25 Dec, 08:00). Nothing here is live.** Open: below the table.

## HDR headroom (25 Dec)

The reef's lead (owns HDR) on the first run: exposure is shared by SDR and HDR, and at the shared -0.75 the open ocean's sun patches fell to about 1.4x SDR white.
Asked: keep the SDR gains, keep sun patches at about 2.5 to 3x SDR white, a number for each scene. Scene notes: `hdr-reef.md`, `hdr-open-ocean.md`, `hdr-big-tank-jellies.md`.

**The final rule.** One shared exposure, `aq_quality.EXPOSURE` -0.75, for every scene that takes the shared post. Bright things come back as light over white, not exposure:
- **Reef:** its own exposure goes back to 0 (`REEF_EXPOSURE`). The deeper water comes from its own light instead: `aq_materials.LOOK`'s veil and `SKY` at 0.6. `day.yaml`'s `built: exposure.bias` stays 0.
- **Open ocean:** shared -0.75; a new platform number `above.window` (default 1) makes only what is seen through the surface brighter: open ocean `window` 2.5, `sun` 8.75.
- **Big tank:** shared -0.75; its surface's sharp patches (lamps through a ripple, Snell's window) x4 and a little whiter (`bigtank_surface.hlsl`).
- **Jellies:** no change. Their own grade clips at 1 and the shared post never reaches them.
- **No `Film*` change; nothing for `grade.py`.** For the lead's HDR pass: leave a view whose `tone_curve_amount` is 0 (the jellies) as it is, or it is tone-mapped twice and crushes.

**How measured.** "x SDR white" is HDR display light over 203 nits: grade.py's `Grade` (white 203, peak 1000, knee 0.6), MaxRGB, from each still's scene-linear EXR.
The lead's figure was reproduced first: frame 785 of the lead's ocean clip gives 581.6 nits = 2.87x (one pixel; 2.84x as a 9x9 box). It is the clip's brightest frame; its median frame is 2.2x.
SDR: 1-99 stops / local / darkest 1%, by `look_contrast`
on the engine's curve applied to the same EXR (an EXR still's own PNG has no curve). Repeat with `python -m aquarium.tools.look_tone_sweep sweep EXR_DIR NAME --bias 0 --hdr` (`headroom_x`, `peak_x`); its `headroom_x` is a 9x9 box over the whole window, which may read a little under the reef's and open ocean's 5x5 figures below (not measured side by side: the builders' processor slots were full).
Today and final: one queue job per scene, both windows in it, `25-063342-{reef,open-ocean,big-tank}`. They repeat the scene runs' stills to the digit. First proposal: the scene runs' own stills of the first run's patch, same frames.

| scene / window | sun patches, x SDR white: today / first proposal / **final** | SDR, today | SDR, first proposal | **SDR, final** | final passes |
|---|---|---|---|---|---|
| reef (one window) | 2.77 (2.88) / 2.54 (2.69) / **2.80 (2.96)** | 6.53 / 0.86 / 0.0081 | 8.01 / 1.10 / 0.0027 | **8.11 / 1.12 / 0.0026** | SDR yes; HDR yes |
| open ocean, left | 1.96 (1.96) / 1.35 (1.35) / **2.63 (2.63)** | 5.01 / 0.48 / 0.0241 | 6.16 / 0.64 / 0.0089 | **6.52 / 0.69 / 0.0089** (top half 3.99 / 0.72 / 0.056) | SDR yes; HDR yes |
| open ocean, right | 2.18 (2.19) / 1.53 (1.54) / **2.79 (2.80)** | 5.05 / 0.51 / 0.0241 | 6.31 / 0.68 / 0.0085 | **6.65 / 0.73 / 0.0085** (top half 4.56 / 0.76 / 0.038) | SDR yes; HDR yes |
| big tank, right | 1.49 / 1.01 / **2.48** | 3.58 / 0.38 / 0.0615 (fails) | 4.91 / 0.53 / 0.0193 | **5.47 / 0.62 / 0.0192** | SDR yes; HDR about 2.5 (low edge) |
| big tank, left | 1.43 / 0.97 / **2.44** | 4.49 / 0.54 / 0.0316 | 5.91 / 0.71 / 0.0090 | **6.47 / 0.79 / 0.0091** | SDR yes; HDR about 2.5 (low edge) |
| jellies, left | 1.01 / 1.01 / **1.01** (no sun: their own glow, graded and clipped at 1) | 7.29 / 0.97 / 0.0018 | the same | **the same** | SDR yes; HDR: nothing to meet |
| jellies, right | 0.96 / 0.96 / **0.96** | 6.94 / 1.05 / 0.0018 | the same | **the same** | SDR yes; HDR: nothing to meet |
| cichlid (paused) | not measured | 11.15 / 2.04 / 0.0003 (left) | 10.92 / 1.94 / 0.0003 | not measured again: no change since (own post, tank fill 0.25) | not measured in HDR |
| goldfish, planted (being built) | not measured | | | | they take the shared post through `aq_scene` (-0.75, bloom 1, local 1.5) and the tank fill 0.25. No sun: lamps. The cichlid showed manual exposure even at 0 is darker than a tank's own; each needs a still, probably an exposure of its own |
| home-reef, terrarium (being built) | not measured | | | | no Unreal module yet; built through `aq_scene`'s shells they inherit the same as goldfish and planted |
| tank-shell (being built) | not measured | | | | its own level: tank fill 0.25 and the shared post |
| kelp, penguins (being built) | not measured | | | | open water: -0.75, their own `ambient` (0.6, 0.5), lower half black, bounce 0.5, `window` 1. By the open ocean's result their surface falls to about 0.6 of today's light in HDR unless they take a `window` of their own (about 2.5, after a still) |
| deep-sea (being built) | not measured | | | | the shared post directly (-0.75, bloom 1, local 1.5). No sun: its bright parts are its own lights; state the figure, nothing to meet |

Statistic: the brightest small box of HDR MaxRGB display light over 203 nits, the brightest pixel in brackets. Reef and open ocean: a 5x5 box over the whole window (the reef's is on the sand's sun patches; its surface shards are only 1.14x even today). Big tank: a 9x9 box over the surface band (top 30%; today's right window has one 2.66x glint pixel). Jellies: a 9x9 box over the window.
First proposal = the first run's patch: reef -0.25; the others at the shared -0.75 with nothing else.

The platform check (1-99 >= 3.5, local >= 0.45, darkest 1% < 0.06) is met by every final window. The reef's water half and the big tank's middle band still miss it, as in the first run (water with little structure).

By eye (sheets in scratch, `look-hdr/`): reef, deeper blue water, shafts that read, coral brighter and with its colour, sand as bright as today. Open ocean: the first run's deep teal and darker school, with whiter, livelier patches in the surface. Big tank: the first run's deep navy and modelled manta belly, under a crisp lit surface instead of a dull grey one. None looks processed.

**What was tried and dropped** (details in the scene notes):
- Reef route (b): caustics 1.5 blotched the sand; the sun's disc x3 changed nothing (not in view).
- Open ocean route (a), exposure 0 with the water's own light x0.6: keeps today's 2.0x only, and the school reads paler. Raising `zenith` would light the fish too.
- Big tank route (a), exposure -0.25 with the fill at 0.6: milkier water, and it still needs the brighter surface. Raising the whole surface light: a milky haze.

**Open, not measured:**
- The reef's second window (the render tool draws only the level's saved camera; never measured in either run). Reef nights and dawn: the veil is 0.6 at every hour, so night water is about 0.74 stop darker unless the night rows' `water` goes x1.67 (a guess; the lead's call).
- The reef's veil and `SKY` as built constants: every reef still used the MPC's `Sky.w` 0.6 as a stand-in (it also takes the snow's sky share, the boat's wash and the fishes' top sheen down a little).
- Big tank at 2.44-2.48x is the low edge of 2.5; about x5 would give 3x (extrapolated, not rendered), but at x4 the patches are already large and white in SDR.
- Open ocean: the lead's clip with the change (worked out: about 3.4x on its brightest frame, 2.8x on a median one). If the lead wants today's HDR exactly, `window` 1.68 / `sun` 5.88.
- Moving pictures of the brighter surfaces (shimmer), the live stream, HEVC, the TVs, an HDR screen, the RTX 4060. Jellies: an HDR form of their grade (not tried).

## The first run (25 Dec, 03:55 to 05:00), amended where the HDR headroom changed it

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
Three parts worked on it, each on its own: **tone** (`tone.md`: exposure, bloom, the curve), **light** (`light.md`: fill from above, dark undersides,
bounce) and **local contrast** (`local.md`: the engine's own local exposure). Target and the measuring tool: `baseline.md`. This note puts them together on
the same frames, says what was kept and what was dropped because it fought the others, and gives the change as patches. **Nothing here is live.**

## The answer

- **All three go in, with one change.** Taken as each part proposed them, the reef got about a stop too dark: the light part's weaker fill and half bounce
  already take the reef's water down 0.3 stop and its shaded coral a stop, and the tone part's exposure -0.75 then went on top. The coral's undersides went black
  (darkest 1% 0.0015, 2% of the window under 0.002 linear), the region the tone part had already rejected for a steeper toe.
  **So the reef gets its own exposure, -0.25** (`aq_level.REEF_EXPOSURE`). **Changed later on 25 Dec (HDR headroom, top): the reef is now at 0, with its water's own light (veil, `SKY`) at 0.6.** At -0.25 the water is much deeper than today (middle sRGB 38,151,195 -> 0,119,170;
  the tone part's choice was 0,109,159, which -0.5 gives here) and the coral is modelled, with colour in its shade. Every other scene keeps the shared -0.75 (`aq_quality.EXPOSURE`): the open ocean's light does not change with the
  light part's levers, and the big tank looks right at -0.75 with its own new light.
- **Every live scene is more real, by eye beside the photographs.** Reef: deeper blue, modelled coral. Open ocean: deeper teal, the school stands out
  from the water. Big tank: deep navy like Churaumi; the manta's belly no longer glows brighter than the water. Nothing is harsh or crushed at the settings kept.
- **Numbers:** every window now meets the platform check. The big tank's right window passed it for the first time (3.58 / 0.38 / 0.062 to 4.91 / 0.53 / 0.019).
  The water alone still misses in the reef (2.40 stops, local 0.33) and in the big tank's middle band (3.45, 0.34): there is too little structure in that water
  for post to stretch. That needs light (pools, shafts, dark shapes), not tone.
- **Dropped for two scenes:** the shared post for the cichlid (it takes it nowhere today, and putting it in makes the tank dim: its own fixed exposure is
  brighter than the shared manual one even at bias 0; by how many stops in the scene was not measured), and local exposure for the jellies (no change at all). The cichlid gets only the tank fill.
- **HDR:** every change acts before the film curve (exposure, bloom, local exposure) or is light, so all of it carries into the lead's HDR picture. Nothing
  changes a `Film*` value, so nothing goes to `grade.py`. HDR peaks fall with the exposure (below).

## The change, file by file

Two patches beside this note, **made again on 25 Dec at 07:00 against the working tree then**, with the HDR headroom changes in (top).
Both pass `git apply --check` from the repo root, and the patched Python files import with a stand-in `unreal`; the open-water shader text fills every number for the open ocean, kelp, the penguins and bubbles.
`aq_tank_shell.py` is no longer in the patch: its owner has already put `FILL_LIGHT` 0.25, `fill()` and the level's call into the working tree (uncommitted, theirs; its `fill()` sets the lower half black itself, and a second call reuses the light).

**`look-real-platform.patch`: the platform's, for the reef's lead. Apply together, rebuild the levels, then one restart of the service** (the reef's level and `day.yaml`'s
`built` must agree, or the service puts the old fill back live):

| file | change | from which part |
|---|---|---|
| `aquarium/unreal/Python/aq_quality.py` | `TONE = {"bloom_threshold": 1.0}`, `EXPOSURE = -0.75` | tone |
| `aquarium/unreal/Python/aq_level.py` | `import aq_quality`; `FILL` 0.30, `FILL_BELOW` sand at about 3%, `SUN_BOUNCE` 0.5, `below()`; **`REEF_EXPOSURE` 0.0** (was -0.25 in the first run); `LOCAL` (detail 1.5, blend 0, bilateral); `post(st, exposure=None)` takes `aq_quality.EXPOSURE` unless given, and `**aq_quality.TONE, **LOCAL`; the reef's `build` calls `post(st, REEF_EXPOSURE)` | tone, light, local; REEF_EXPOSURE and `post`'s argument are this note's |
| `aquarium/unreal/Python/aq_materials.py` | **the reef's `LOOK`: `VEIL_TOP`, `VEIL_MID`, `VEIL_LOW` and `SKY` at 0.6 of today's** (the reef's materials must be built again, then its level) | HDR headroom (hdr-reef.md) |
| `aquarium/unreal/Python/aq_open_water.py` | defaults `ambient` 0.30, `exposure` `aq_quality.EXPOSURE`, `below` black, `bounce` 0.5; the sun takes `bounce`, the sky light `below`; **`above.window` 1.0 and `numbers()`'s `WINDOW`** | tone, light; window: HDR headroom (hdr-open-ocean.md) |
| `aquarium/unreal/Shaders/open_water_surface.hlsl` | **`over` times `@OW_WINDOW@`**: what is seen through the surface only (`zenith` also lights the fish, so it is not the lever) | HDR headroom |
| `aquarium/handover/platform/open-water.md` | the `above` row names `window` | HDR headroom |
| `aquarium/unreal/Python/aq_scene.py` | `Scene.shells()` calls `aq_tank_shell.fill()` once | light |
| `aquarium/scene/day.yaml` | `built: sky.intensity` 0.30 (= `FILL`). `built: exposure.bias` stays 0.0 | light |

`built: exposure.bias` must equal the reef level's own bias (`REEF_EXPOSURE`, now 0, so no change): the service asks the engine for its own values (`SMParams.cpp` 230 returns
the level's volume bias), and only when an engine does not answer does it take `built` from `day.yaml`. It then sends `built + the hour's offset` as the window's
`AutoExposureBias`, which overrides the level's bias (HDR constraint 3). If `REEF_EXPOSURE` ever moves off 0, `built` moves with it.

**`look-real-scenes.patch`: each scene's own, for its owner** (after the platform patch: they use `aq_level.below` and `aq_level.post`'s argument):

| file | owner | change |
|---|---|---|
| `aquarium/unreal/Python/aq_bigtank.py` | the big tank's lead | `BOUNCE` 0.5 (was 1.0); the sky light's lower half by `aq_level.below` (sand). Measured here for the first time (below) |
| `aquarium/unreal/Shaders/bigtank_surface.hlsl` | the big tank's lead | **the surface's sharp patches (lamps through a leaning ripple, Snell's window) x4 and a little whiter**; the dim glow and the mirror as they are. Then `bigtank_still --steps materials --only surface` and the level |
| `aquarium/scene/open-ocean.json` | the open ocean's owner | **`water.above`: `sun` 3.5 -> 8.75, `window` 2.5** (needs the platform patch first: `whole()` refuses a number it does not know) |

**Nothing for the cichlid or the jellies** (both tried, both dropped; numbers below):
- **Cichlid:** the tone part proposed that it take the shared post (`aq_level.post` before its own grade). Measured, that fights it. The shared post's manual exposure at
  bias 0 is already darker than the cichlid's own fixed histogram exposure (water behind the rocks 0.0066 -> 0.0020 linear, lit rock tops 0.37 -> 0.16). At -0.75 the tank goes dim:
  14.6 stops, rock tops 0.07, middle sRGB 0,3,20. So the cichlid keeps its own post and gets only the platform's tank fill (`aq_tank_shell.fill`, 0.25), which lifts
  its rock shade half a stop and harms nothing. Its real fault stays the water's own light (`Veil`), for its owner (light.md).
- **Jellies:** local exposure 1.5 changed nothing measurable (7.29 / 0.97 / 0.0018 before and after, mean 0.2 codes) and costs about 0.25 ms a window, so `aq_jellies.py`
  is left alone (the local part had proposed `**aq_level.LOCAL` in its post). They take no tone either: their own post, tone curve off (tone.md).

**The open ocean** sets its own `ambient` 0.65 and has no `exposure` of its own, so it takes the shared -0.75; since the HDR headroom work it also takes `window` 2.5 and `sun` 8.75 (above).

The exact diffs follow at the end of this note.

## Before and after, same frames

Each pair was made in one queue job on the P4000 (jobs `25-035917-{reef,open-ocean,big-tank,jellies,cichlid}`, `25-041052-reef`), 2560x1440, the live
settings of baseline.md. "After" is the three parts as patched, put in **in memory only**: the light by the light part's `light_try.py` on the open level (put back in the same job),
or for the big tank by its own pose switch `bounce0.5` and the hook's `sky_lower`. Post values went through `aquarium/tools/look_tone_hook.py` into the world Movie Render Queue draws, never the saved level.
Nothing was saved or published. Exposure: each still's own post volume bias as stated (no service bias). Figures: 1-99 stops / local rms / darkest 1%; middle = median sRGB of the
band 42-58% down.

| window | before | after | middle sRGB before -> after | meets |
|---|---|---|---|---|
| reef (one window), at -0.25 | 6.49 / 0.86 / 0.0083 | **8.11 / 1.11 / 0.0025** | 38,151,195 -> 0,119,170 | yes |
| reef, top half (water) | 1.57 / 0.21 / 0.164 | 2.40 / 0.33 / 0.079 | 56,161,198 -> 13,130,175 | no (range, local, darkest) |
| reef, bottom half (coral, sand) | 6.79 / 1.20 / 0.0072 | 8.46 / 1.53 / 0.0021 | | yes |
| open ocean, left | 5.00 / 0.47 / 0.0242 | **6.15 / 0.63 / 0.0089** | 0,142,156 -> 0,101,115 | yes |
| open ocean left, top half | 2.59 / 0.42 / 0.138 | 3.66 / 0.61 / 0.057 | | **yes** (was no) |
| open ocean, right | 5.05 / 0.51 / 0.0241 | **6.31 / 0.67 / 0.0085** | 0,144,157 -> 0,101,115 | yes |
| open ocean right, top half | 3.11 / 0.45 / 0.099 | 4.25 / 0.65 / 0.039 | | **yes** (was no) |
| big tank, right (no animal) | 3.58 / 0.38 / 0.0615 | **4.91 / 0.53 / 0.0193** | 23,124,198 -> 0,79,153 | **yes** (was no) |
| big tank right, 20-80% down | 2.60 / 0.25 / 0.069 | 3.45 / 0.34 / 0.022 | | no (range by 0.05, local) |
| big tank, left (manta at the glass) | 4.47 / 0.54 / 0.0318 | **5.87 / 0.71 / 0.0092** | 33,117,179 -> 9,66,125 | yes |
| big tank left, right half 20-80% down | 4.86 / 0.48 / 0.0233 | 6.44 / 0.64 / 0.0056 | | yes |
| jellies, left (local only; tone and light do not reach them) | 7.29 / 0.97 / 0.0018 | 7.29 / 0.97 / 0.0018 | 8,13,32 -> 8,13,32 | yes; no change, dropped |
| cichlid, left, with the platform (tank fill 0.25) | 11.15 / 2.04 / 0.0003 | **10.92 / 1.94 / 0.0003** | 1,19,61 -> 1,21,66 | yes (harsh as before, a little less) |
| cichlid left, its water band | 4.26 / 0.41 | 4.74 / 0.43 | | |
| cichlid left, + the shared post at -0.75 (dropped) | | 14.62 / 2.02 / 0.0000 | -> 0,3,20 | crushed |
| cichlid left, + the shared post at 0 (dropped) | | 13.31 / 2.03 / 0.0000 | -> 1,7,36 | darker than today |

The photographs (baseline.md): 3.2 to 5.2 stops, local 0.44 to 0.83, darkest 1% 0.006 to 0.055; middle water 28,102,161 / 25,106,121 / 2,59,135 / 1,36,71.

Patches placed by hand (light/measure.py's places; within about a third of a stop), linear:
- reef: water mid 0.324 -> 0.208, sand 0.443 -> 0.297, shaded coral (5th percentile of the reef band) 0.0109 -> 0.0036.
- open ocean left: water 0.256 -> 0.129, school core 0.113 -> 0.048 (0.44 -> 0.38 of the water beside it).

**The reef, how -0.25 was chosen.** From the scene-linear EXR of the same frame (all three parts at -0.75), offline with the engine's curve
(`look_tone_sweep`; against the engine's own PNG of that frame: 0.50 codes apart, 8.64 against 8.63 stops):

| reef, all three, exposure | whole | water half | water half median | share under 0.002 linear | by eye |
|---|---|---|---|---|---|
| -0.75 (as proposed) | 8.64 / 1.17 / 0.0015 | 2.67 / 0.37 / 0.046 | 0.114 | 2.07% | coral undersides black |
| -0.50 | 8.43 / 1.14 / 0.0018 | 2.55 / 0.35 / 0.060 | 0.144 | 1.13% | coral starts to go muddy |
| **-0.25 (kept)** | **8.11 / 1.11 / 0.0025** | **2.40 / 0.33 / 0.079** | **0.181** | **0.21%** | **deeper water, coral modelled, colour in the shade** |
| 0 | 7.77 / 1.07 / 0.0033 | 2.22 / 0.31 / 0.101 | 0.224 | | water still milky |
| tone alone, -0.75 (engine, tone.md) | 7.64 / 0.99 / 0.0030 | 2.01 / 0.27 / 0.074 | | 0.02% | |

Two softer lights were tried on the same frame instead of moving the exposure (job `25-041052-reef`): fill 0.30 with the bounce left at 1, and fill 0.45
with bounce 0.5. At -0.75 both measure as the full light does at -0.5 (8.37 and 8.39 stops, darkest 1% 0.0018), so there is nothing to gain by
weakening the light rather than the exposure. The light is the part that models the coral and gives the water its little structure: at the same middle water
(all three at -0.5, whole-window middle 0,106,157, against tone alone at -0.75, 0,109,159) the water half has local 0.35 against 0.27, of which local exposure gives about 0.03. So it stays whole.

## HDR

**Superseded by "HDR headroom (25 Dec)" at the top.** The table below is the first run's. Its big tank "668 nits" is one glinting pixel: as a patch the surface sat at 1.01x SDR white.

The lead's live HDR takes the picture after exposure, bloom and local exposure and before the film curve, and applies `grade.py`'s copy of the curve. Everything
kept acts there or is light, so it all carries into HDR. Figures from the scene-linear EXR of each "after" with the lead's curve (white 203 nits, knee 0.6,
peak 1000), measured on display light (`look_tone_sweep --hdr`): 1-99 / local / darkest 1% / brightest.

| window | HDR before (tone.md, same frames) | HDR after |
|---|---|---|
| reef | 6.68 / 0.87 / 0.0082 / 578 nits | 8.13 / 1.11 / 0.0025 / 540 nits |
| open ocean left | 5.32 / 0.49 / 0.0243 / 389 nits | 6.21 / 0.64 / 0.0088 / 265 nits |
| big tank right | not measured | 4.93 / 0.54 / 0.0194 / 668 nits |

What it means for each:
- **Reef:** HDR's range and local contrast are within 0.02 stop of SDR's (8.13 / 1.11 against 8.11 / 1.11). Its brightest shards keep 540 nits (they were 416 with the tone part's -0.75), because the reef's exposure is only -0.25.
- **Open ocean:** the surface shards fall from about 390-440 to 265 nits, 1.3 times SDR white: the HDR picture has little above SDR there.
  Brighter shards would come from the sun and the surface (more light over 1), not the exposure.
- **Big tank:** its lamps' highlights reach 668 nits, the most of any scene: its bright surface is where HDR shows.
- **Jellies and cichlid:** not measured in HDR (no EXR made).
- **Reef nights:** the hour's exposure adds to the level's, so nights are 0.25 stop darker than tonight's, and they have less fill as well (`sky` 0.30 times the hour's factor).
  To keep tonight's night exposure, add +0.25 to the night rows (0.0 and 4.4: -1.1 to -0.85; 5.4: -0.85 to -0.6). **Not measured;** the reef's lead decides.

## What was tried and dropped

- **The tone part's -0.75 on the reef**, with the light part's light: the coral undersides black (above). Kept on every other scene.
- **Weakening the light instead** (fill 0.30 bounce 1; fill 0.45 bounce 0.5, with -0.75): no better than full light at -0.5 (above).
- From the parts themselves, still dropped: a steeper film toe or slope (crushes; HDR needs it in `grade.py`), `r.TonemapperGamma`, the engine's 8-bit dither override,
  local exposure above 1.5 or with blurred blend (processed look, halos), a plain Gaussian or guided filter of our own, contact shadows and barn doors (moved
  nothing), film grain (banding after HEVC not measured).

## Not measured

- Anything on the live stream: HEVC, banding, the TVs.
- Cost on the RTX 4060: the bloom setup pass, local exposure (+0.25 ms a window on the P4000), the tank shell's added sky light.
- The reef's second window and its night; any right window of the cichlid; kelp, deep sea, penguins, goldfish, planted, home reef, terrarium (they take the shared
  values: `ambient` 0.30, bounce 0.5 and -0.75 for the open-water family, fill 0.25 for the tank shell; by the reef's result the open-water family at fill 0.30
  may want its own exposure nearer -0.25, a guess, not measured; take each only after a still of it against the check).
- **The other tank-shell scenes** (goldfish, planted, home reef, terrarium): those without a post volume of their own take `aq_level.post`'s manual exposure,
  and in the shell's lamp light the cichlid showed that manual exposure at 0 is already darker than its own (above). At -0.75 they may well be too dark:
  each needs a still against the check before it goes out, and probably an exposure of its own.
- A moving picture of the shimmer of fine detail with local exposure on (the clip below is the only moving look).

## The clip

`<workspace>/review/look-real-black/clip.mp4` (`C:\Users\Greg\sm-aquarium\review\look-real-black\`), with `card.json`: the reef, 6 s as it is now, then the same 6 s
with the final proposal (exposure 0, veil and `SKY` x0.6 by the MPC's `Sky.w`, the light part's light, bloom threshold 1, local exposure 1.5), 1920x1080 at 60 frames a second from the engine
(job `25-063553-reef`, Movie Render Queue, half the lines), H.264. It replaced the first run's clip (exposure -0.25, job `25-041808-reef`); the card's question is unchanged.
The reef because it changes most visibly: the water goes from milky cyan to deeper blue, the coral gains shade, and the small fish stand out against the water.
The question: "Does the reef look more like real water, without going too dark?"

## How to repeat

- The jobs: `look-real/combined/add_jobs.py` (scratch); the hook is `aquarium/tools/look_tone_hook.py` (now also takes enum names and `sky_lower`).
- Measure: `python -m aquarium.tools.look_contrast PICTURE[::box]`; exposure sweeps and HDR: `python -m aquarium.tools.look_tone_sweep sweep EXR_DIR NAME --bias ... --hdr`.
- HDR headroom: `look_tone_sweep ... --hdr` now also gives `headroom_x` (brightest 9x9 box of grade.py's MaxRGB / 203) and `peak_x` (brightest pixel).
- The combine's jobs (scratch, `look-hdr/final/`): `add_jobs.py` (today and final, one job per scene), `clip_job.py` and `make_clip.sh` (the clip). The scene runs' own: their notes.

## The exact diffs

As made again on 25 Dec, 07:00 (the files beside this note are the same text).

`look-real-platform.patch`:

```diff
--- a/aquarium/unreal/Python/aq_quality.py
+++ b/aquarium/unreal/Python/aq_quality.py
@@ -12,6 +12,17 @@
     "r.TSR.History.ScreenPercentage": 100, "r.MotionBlurQuality": 0, "r.DepthOfFieldQuality": 0,
     "r.Lumen.Reflections.Allow": 0,                    # water on wet flesh hardly reflects, and the surface makes its own mirror
 }
+# The tone every level's shared post volume starts with (aq_level.post); a scene's own grade goes over it (aquarium/handover/platform/look/tone.md).
+# Post-process values, not console variables: they live in the level, so they never leak to the next scene and need no PUT_BACK. HDR (wip/hdr/PLAN.md)
+# takes its picture after them and before the film curve, so they carry into it. Not here, on purpose: the film curve (the engine's own; a change must
+# reach the lead's grade.py), local exposure (off by default: no pass runs), film grain (0: the plug-in dithers before NV12; banding not measured).
+TONE = {
+    "bloom_threshold": 1.0,             # only light over 1 blooms (lamp shards in the surface, glints); at -1 every pixel did, a veil over the darks
+}
+# Exposure bias that puts the middle water near 0.12 linear on the shared sun and sky (open ocean and big tank measured, 25 Dec); a scene with its own light sets its own
+# (the reef: aq_level.REEF_EXPOSURE 0). It also lowers HDR's highlights, so a sunlit scene at it gets its bright parts back from light over white, not exposure
+# (open water's above.window, the big tank's surface): sun patches about 2.5-3x SDR white (aquarium/handover/platform/look/README.md, "HDR headroom")
+EXPOSURE = -0.75
 QUALITY = {
     "laptop": {"sg.ShadowQuality": 2, "sg.GlobalIlluminationQuality": 2, "sg.ReflectionQuality": 1, **COMMON,
                "r.VolumetricFog.GridPixelSize": 12, "r.VolumetricFog.GridSizeZ": 96},
--- a/aquarium/unreal/Python/aq_level.py
+++ b/aquarium/unreal/Python/aq_level.py
@@ -3,11 +3,26 @@
 import math
 
 import unreal
+import aq_quality
 import aq_sea
 from aq_lib import MAT, ROOT, TEX, eal, log, setp
 
 LEVEL = ROOT + "/Reef"
 SUN_LUX = math.pi          # a white card facing the sun at the reef's crest is 1.0 in the picture's light
+# Light from above, dark undersides (docs/AQUARIUM_PLATFORM.md, "Light and tone"; aquarium/handover/platform/look/light.md). Shared: open water and the tank shell use them too
+FILL = 0.30                # the reef's light from all round (was 0.65): with it, shaded coral 0.011 -> 0.0056 linear (p5), open water 0.32 -> 0.26 (25 Dec, measured)
+FILL_BELOW = (0.045, 0.042, 0.035)     # the sky light's lower half: sand-coloured, about 3% of what comes from above
+SUN_BOUNCE = 0.5           # the sun's light back off the sand (Lumen): wet sand gives back about half of what the dry albedo of the material says
+# The reef's own exposure, not the shared aq_quality.EXPOSURE (-0.75): at -0.75 with FILL and SUN_BOUNCE above the coral's undersides went black, and
+# any exposure below 0 takes the sand's sun patches off HDR (2.88x SDR white today, 2.70x at -0.25). So the reef keeps 0 and gets its deeper water
+# from its own light instead: aq_materials.LOOK's veil and SKY at 0.6 (middle sRGB 37,151,195 -> 0,124,171; 6.53 -> 8.11 stops; sun patches 2.95x)
+# (aquarium/handover/platform/look/README.md and hdr-reef.md, 25 Dec, measured)
+REEF_EXPOSURE = 0.0
+
+
+def below(sc, colour=FILL_BELOW):
+    """A sky light's lower half: nothing of the map's own, only `colour` (sand at a few percent; black in open sea)."""
+    setp(sc, lower_hemisphere_is_black=True, lower_hemisphere_color=unreal.LinearColor(*colour, 1.0))
 
 
 def rot(r):
@@ -77,7 +92,7 @@
     log("placed", n, "instances of", len(sc["groups"]), "meshes")
     water(st, sc["surface_y"])
     light(st, sc["sun"])
-    post(st)
+    post(st, REEF_EXPOSURE)
     camera(st, sc["camera"])
     if not les.save_current_level():
         log("FAILED to save the level: is another engine holding it open?")
@@ -110,23 +125,32 @@
     # the light function is carried at a quarter, so the light is four times as strong
     setp(lc, intensity=SUN_LUX * 2.3 * 4.0, mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=1.2,
          light_function_material=eal.load_asset(MAT + "/L_Sun"), light_function_scale=unreal.Vector(1, 1, 1),
-         light_function_fade_distance=1e7, atmosphere_sun_light=False, volumetric_scattering_intensity=3.4, cast_volumetric_shadow=True)
+         light_function_fade_distance=1e7, atmosphere_sun_light=False, volumetric_scattering_intensity=3.4, cast_volumetric_shadow=True,
+         indirect_lighting_intensity=SUN_BOUNCE)
     lc.set_light_color(unreal.LinearColor(*sun["colour"], 1), False)
     sc = st.actor(unreal.SkyLight, "ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
     setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP,
-         cubemap=eal.load_asset(TEX + "/T_Sky"), intensity=0.65, volumetric_scattering_intensity=0.0, real_time_capture=False, lower_hemisphere_is_black=False)
+         cubemap=eal.load_asset(TEX + "/T_Sky"), intensity=FILL, volumetric_scattering_intensity=0.0, real_time_capture=False)     # scene/day.yaml built.sky.intensity is the same number
+    below(sc)
     sc.recapture_sky()
 
 
-def post(st):
+# Local contrast for every scene (look-real, 25 Dec; aquarium/handover/platform/look/local.md): the engine's own local exposure with its contrast
+# scales left at 1, so only detail is lifted: in the tonemap pass, on scene-linear light before the film curve, so the HDR picture has it too.
+# Blend 0: the base is the bilateral grid alone; the engine's blurred luminance (about 111 px at 2560) is a plain Gaussian and leaves halos.
+LOCAL = dict(local_exposure_method=unreal.LocalExposureMethod.BILATERAL, local_exposure_detail_strength=1.5, local_exposure_blurred_luminance_blend=0.0)
+
+
+def post(st, exposure=None):
+    """The shared post volume. exposure: this level's own bias, if not the shared aq_quality.EXPOSURE."""
     pp = st.actor(unreal.PostProcessVolume, "grade")
     pp.set_editor_property("unbound", True)
     s = pp.get_editor_property("settings")
-    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=0.0,
+    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=aq_quality.EXPOSURE if exposure is None else float(exposure),
                      auto_exposure_apply_physical_camera_exposure=False, bloom_intensity=0.25, vignette_intensity=0.0,
                      motion_blur_amount=0.0, expand_gamut=0.0, blue_correction=0.0, film_grain_intensity=0.0, scene_fringe_intensity=0.0,
                      dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.LUMEN,
-                     reflection_method=unreal.ReflectionMethod.NONE).items():
+                     reflection_method=unreal.ReflectionMethod.NONE, **aq_quality.TONE, **LOCAL).items():
         s.set_editor_property("override_" + k, True)
         s.set_editor_property(k, v)
     pp.set_editor_property("settings", s)
--- a/aquarium/unreal/Python/aq_open_water.py
+++ b/aquarium/unreal/Python/aq_open_water.py
@@ -18,6 +18,7 @@
 
 import unreal
 import aq_level
+import aq_quality
 import aq_scene
 import aq_sea
 from aq_lib import MPC, PROJECT, ROOT, eal, log, setp
@@ -33,12 +34,15 @@
     "haze": {"level": [0.01, 0.08, 0.12], "up": [1.5, 1.5, 1.2], "side": 0.3, "glow": [0.0, 0.0, 0.0], "glow_tight": 6.0},
     "down": [0.25, 0.06, 0.06],
     "sun": {"up": 60.0, "to": 0.0, "colour": [1.0, 0.97, 0.93], "strength": 2.3},
-    "above": {"horizon": [0.23, 0.32, 0.37], "zenith": [2.0, 2.75, 3.2], "sun": 1.7},
+    "above": {"horizon": [0.23, 0.32, 0.37], "zenith": [2.0, 2.75, 3.2], "sun": 1.7, "window": 1.0},      # window: times what is seen through the surface only
     "surface_look": {"steep": 1.9, "soft": 0.07, "mirror": 1.25},
     "caustics": {"much": 1.0, "fade_m": 25.0},
     "shafts": {"colour": [0.08, 0.60, 0.95], "from": 1.0, "gain": 1.6, "fine_m": 0.09, "strength": 3.4, "forward": 0.55},
     "specks": {"box": [4.0, 4.0, 5.0], "at": [2.05, 0.0, 0.6], "size_mm": [0.22, 0.67], "few": 3.0, "sink_mm_s": 10.0, "stray_mm_s": 10.0, "colour": [0.76, 0.85, 0.9]},
-    "ambient": 0.65, "far": 45.0, "exposure": 0.0, "bloom": 0.25, "sea": {},
+    "ambient": 0.30, "far": 45.0, "exposure": aq_quality.EXPOSURE, "bloom": 0.25, "sea": {},
+    # the sky light's lower half instead of the map's own: black in open sea, the bed's colour at a few percent over sand (aq_level.FILL_BELOW);
+    # and the sun's light back off the bed (Lumen) (aquarium/handover/platform/look/light.md)
+    "below": [0.0, 0.0, 0.0], "bounce": 0.5,
 }
 FINE = "r.VolumetricFog.LightFunction.DirectionalLightSupersampleScale"      # the sheet on which the engine draws the shafts' pattern: at 4 a dot of it is a third of a metre wide
 SEA = {"wind": "sm.Sea.Wind", "direction": "sm.Sea.Direction", "fetch": "sm.Sea.Fetch", "chop": "sm.Sea.Chop", "gust": "sm.Sea.Gust", "swell": "sm.Sea.Swell", "wander": "sm.Sea.Wander"}
@@ -94,7 +98,7 @@
         "SURFACE": float(w["surface"]), "BED": float(w["bed"]), "LOSS": w["loss"], "FOG": float(min(w["loss"])), "NEUTRAL": float(w["neutral"]),
         "HAZE": hz["level"], "UP": hz["up"], "SIDE": float(hz["side"]), "GLOW": hz["glow"], "GLOW_TIGHT": float(hz["glow_tight"]),
         "DOWN": w["down"], "DOWN_GREY": float(min(w["down"])), "FAR": float(w["far"]),
-        "HORIZON": w["above"]["horizon"], "ZENITH": w["above"]["zenith"], "SUN": float(w["above"]["sun"]),
+        "HORIZON": w["above"]["horizon"], "ZENITH": w["above"]["zenith"], "SUN": float(w["above"]["sun"]), "WINDOW": float(w["above"]["window"]),
         "STEEP": float(look["steep"]), "SOFT": float(look["soft"]), "MIRROR": float(look["mirror"]),
         "AMBIENT": float(w["ambient"]), "SUNLIGHT": [w["sun"]["strength"] * c for c in linear(w["sun"]["colour"])],
         "FLOOR": w.get("floor") or [0.0, 0.0, 0.0],
@@ -265,7 +269,8 @@
         lc = st.actor(unreal.DirectionalLight, "sun", (0, 0, 1000), turn).get_component_by_class(unreal.DirectionalLightComponent)
         setp(lc, intensity=aq_level.SUN_LUX * w["sun"]["strength"] * 4.0, mobility=unreal.ComponentMobility.MOVABLE, light_source_angle=1.2,          # its light function is carried at a quarter
              light_function_material=eal.load_asset(S.path(S.called("L_%s_Sun" % S.name))), light_function_scale=unreal.Vector(1, 1, 1), light_function_fade_distance=1e7,
-             atmosphere_sun_light=False, volumetric_scattering_intensity=w["shafts"]["strength"] / THIN, cast_volumetric_shadow=True)
+             atmosphere_sun_light=False, volumetric_scattering_intensity=w["shafts"]["strength"] / THIN, cast_volumetric_shadow=True,
+             indirect_lighting_intensity=float(w["bounce"]))
         lc.set_light_color(unreal.LinearColor(*w["sun"]["colour"], 1), False)
         sky = S.path(self.daylight_map)
         if not eal.does_asset_exist(sky):
@@ -273,7 +278,8 @@
             sky = ROOT + "/Tex/T_Sky"
         sc = st.actor(unreal.SkyLight, "ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
         setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(sky), intensity=w["ambient"],
-             volumetric_scattering_intensity=0.0, real_time_capture=False, lower_hemisphere_is_black=False)
+             volumetric_scattering_intensity=0.0, real_time_capture=False)
+        aq_level.below(sc, w["below"])
         sc.recapture_sky()
         aq_level.post(st)
         pp = next(a for a in st.acts.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume))
--- a/aquarium/unreal/Python/aq_scene.py
+++ b/aquarium/unreal/Python/aq_scene.py
@@ -414,7 +414,9 @@
 
     def shells(self, st):
         """The inside of each TV's tank: a tank's dress() begins with this."""
-        return {tv: aq_tank_shell.shell(self.tank, tv, st) for tv in self.tank["screens"]}
+        made = {tv: aq_tank_shell.shell(self.tank, tv, st) for tv in self.tank["screens"]}
+        aq_tank_shell.fill(self.tank, st)
+        return made
 
     def _posed(self, animals):
         """[(mesh, rows)] of the poses named, joined by +; "moment": the scene's own world at one second."""
--- a/aquarium/unreal/Python/aq_materials.py
+++ b/aquarium/unreal/Python/aq_materials.py
@@ -17,10 +17,11 @@
 LOOK = {
     # SURFACE_M, the height of the calm surface, is the scene's surface_y (build)
     "SIGMA": (0.300, 0.150, 0.130), "SIGMA_FOG": 0.130,       # loss per metre, red green blue; the fog carries the smallest
-    "VEIL_TOP": (0.026, 0.200, 0.42), "VEIL_MID": (0.013, 0.052, 0.185), "VEIL_LOW": (0.007, 0.028, 0.110),
+    # the water's own light, 0.6 of 24 Dec's: the depth from the water, not the exposure, so the sand's sun patches keep HDR's headroom (look/hdr-reef.md, 25 Dec)
+    "VEIL_TOP": (0.0156, 0.120, 0.252), "VEIL_MID": (0.0078, 0.0312, 0.111), "VEIL_LOW": (0.0042, 0.0168, 0.066),
     "SHAFT_ALBEDO": (0.08, 0.60, 0.95),
     "LF_GAIN": 4.0,
-    "SKY": 1.7, "REEF_LIGHT": 0.9,
+    "SKY": 1.02, "REEF_LIGHT": 0.9,                                   # SKY 1.7 until 25 Dec: 0.6 of it, with the veil (look/hdr-reef.md)
     # the surface: how much lighter its mirror is than the water behind, how much steeper its waves look than they are, and the least spread of tilts within a glint;
     # the caustics' share of the sun on the reef; how bright a line has to be to make a beam, and the beam's strength
     "MIRROR": 1.25, "STEEP": 1.9, "GLINT_SOFT": 0.07, "CAUSTIC": 1.0, "RAY_FROM": 1.0, "RAY_GAIN": 1.6,
--- a/aquarium/unreal/Shaders/open_water_surface.hlsl
+++ b/aquarium/unreal/Shaders/open_water_surface.hlsl
@@ -46,7 +46,9 @@
 float3 us = ow.to_sun();
 float3 sun_air = normalize(float3(us.xy * 1.333, sqrt(max(1 - 1.777 * dot(us.xy, us.xy), 0.04))));
 float mu = saturate(dot(tr, sun_air));
-float3 over = ow.above(tr, p) * Sky.rgb * Sky.w;
+// above.window: the sky seen through the window only, not the light it sends down (ZENITH lights the fish too). The open ocean's 2.5 keeps its sun patches
+// at about 2.5-3x SDR white for HDR at the shared exposure -0.75 (aquarium/handover/platform/look/hdr-open-ocean.md, 25 Dec)
+float3 over = ow.above(tr, p) * Sky.rgb * Sky.w * @OW_WINDOW@;
 float3 disc = SunColor.rgb * @OW_SUN@ * Sun.w * (0.8 * mu * mu * mu + 3.0 * pow(mu, 24.0) + 18.0 * pow(mu, 400.0));
 float3 col = lerp(mirror, over + disc, inside * share);
 // foam on the crests that fold over: light comes through it from everywhere, and it is no mirror
--- a/aquarium/handover/platform/open-water.md
+++ b/aquarium/handover/platform/open-water.md
@@ -69,7 +69,7 @@
 | `haze` | `level`: the water's own light straight ahead; `up`: how fast it grows with height (e to the `up` times the sine of the height: 1.5 is 4.5 times straight up); `side`: more towards the sun's side; `glow`, `glow_tight`: a bright place round the sun, and how small |
 | `down` | [r, g, b] daylight lost for each metre of depth |
 | `sun` | `up`: degrees above level, **under water** (never under 41); `to`: degrees from straight ahead to the right; `colour`; `strength` |
-| `above` | `horizon`, `zenith`: the sky through the surface; `sun`: the disc |
+| `above` | `horizon`, `zenith`: the sky through the surface; `sun`: the disc; `window` (default 1): times what is seen through the surface only (`zenith` also lights what swims) |
 | `floor` | the floor's colour in sunlight, if the surface mirrors one. Left out in deep water |
 | `surface_look` | `steep`: how much steeper its waves look than they are; `soft`: the least spread of a glint; `mirror`: its mirror against the water behind |
 | `caustics` | `much` 0..1; `fade_m`: depth by which two thirds of the lines are gone |
--- a/aquarium/scene/day.yaml
+++ b/aquarium/scene/day.yaml
@@ -40,7 +40,7 @@
   sun.shafts: 3.4
   sun.color: [1.0, 0.9301, 0.8469]
   sun.dir: [0.4997, 0.86603, 0.01745]
-  sky.intensity: 0.65
+  sky.intensity: 0.30                     # = aq_level.FILL (was 0.65; look/light.md)
   sky.color: [1.0, 1.0, 1.0]
   water.color: [1.0, 1.0, 1.0]
   exposure.bias: 0.0
```

`look-real-scenes.patch`:

```diff
--- a/aquarium/unreal/Python/aq_bigtank.py
+++ b/aquarium/unreal/Python/aq_bigtank.py
@@ -33,7 +33,9 @@
                             # at 0.34 four fifths of the light on a shark's flank and nearly all under it was this fill ("still a bit too translucent"); at 0.20
                             # a flank was as dark as a belly
 KEPT_KB = 16384              # of each rock's and each animal's mesh, never streamed out (loaded(): the rocks are 4 to 9 MB, the animals 0.1 to 7)
-BOUNCE = 1.0                # the lamps' light coming back up off the sand and rock (Lumen), against what the engine works out from their colour
+BOUNCE = 0.5                # the lamps' light coming back up off the sand and rock (Lumen), against what the engine works out from their colour. 1.0 until 25 Dec:
+                            # on the reef, halving it took shaded coral down a third of a stop (look/light.md). Here, with the sky light's lower half at sand
+                            # and the shared tone (25 Dec): right window 3.58 -> 4.91 stops, darkest 1% 0.062 -> 0.019; the manta's belly no longer brighter than the water
 SOURCE = 10.0               # the lamps' width from below (degrees), which is how soft every shadow's edge is (level())
 BEAMS = 0.10                # the lamps' light scattered by the water. 0.3 until the lamps stood over the tank (24 Dec): the fog throws light on the way it was going, so lamps that lean away from the room put half as much again of it in front of everything (a black card 10 m in read .30 of the water beside it, most of it this). 0.6 (24 Dec) gave no shafts and veiled what is near the glass. At 1.0 it added more than the water's own light: the water read 2 to 2.5 times the film's
 
@@ -740,7 +742,8 @@
     # shadow_source_angle_factor (which would leave the highlights alone) changed no edge here: the engine's virtual shadow maps do not read it
     sc = st.actor(unreal.SkyLight, "tank ambient", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
     setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(TEX + "/T_BigTankSky"),
-         intensity=AROUND * sky, volumetric_scattering_intensity=0.0, real_time_capture=False, lower_hemisphere_is_black=False)
+         intensity=AROUND * sky, volumetric_scattering_intensity=0.0, real_time_capture=False)
+    aq_level.below(sc)                  # bellies and crevices: nothing from below but the sand at a few percent
     sc.recapture_sky()
     aq_level.post(st)
     grade(st)
--- a/aquarium/unreal/Shaders/bigtank_surface.hlsl
+++ b/aquarium/unreal/Shaders/bigtank_surface.hlsl
@@ -42,5 +42,9 @@
 // Snell's window: within 48.6 degrees of straight up (lean over 0.66) the room above shows through, bright; outside it the skin is a mirror. From
 // in front of the screen, 3.4 m down and 8 m from the nearest surface in view, a sight line is 70 degrees off it: only a steep ripple gets there
 float window = smoothstep(0.60, 0.70, lean);
-float3 lit = lerp(float3(0.20, 0.62, 1.0), float3(0.42, 0.86, 1.0), zone) * ((lamps * (0.9 * glow + 3.4 * through) + 0.6 * through * dim + 3.0 * window) * keep);
+// the lamps through a leaning ripple and Snell's window are light over white: four times what they were and a little whiter, so that HDR has a surface
+// to open (about 2.5x SDR white at the shared exposure -0.75; platform/look/hdr-big-tank-jellies.md, 25 Dec). The dim glow between them stays as it was
+float3 tint = lerp(float3(0.20, 0.62, 1.0), float3(0.42, 0.86, 1.0), zone);
+float3 hot = lerp(tint, float3(0.80, 0.95, 1.0), 0.5);
+float3 lit = (tint * (lamps * 0.9 * glow + 0.6 * through * dim) + hot * 4.0 * (lamps * 3.4 * through + 3.0 * window)) * keep;
 return (mirror + lit) * bt.tint(path);
--- a/aquarium/scene/open-ocean.json
+++ b/aquarium/scene/open-ocean.json
@@ -122,7 +122,8 @@
     3.6,
     3.9
    ],
-   "sun": 3.5
+   "sun": 8.75,
+   "window": 2.5
   },
   "surface_look": {
    "steep": 1.9,
```

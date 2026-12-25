# Light and tone: the three parts put together (25 Dec, 03:55 to 05:00)

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
Three parts worked on it, each on its own: **tone** (`tone.md`: exposure, bloom, the curve), **light** (`light.md`: fill from above, dark undersides,
bounce) and **local contrast** (`local.md`: the engine's own local exposure). Target and the measuring tool: `baseline.md`. This note puts them together on
the same frames, says what was kept and what was dropped because it fought the others, and gives the change as patches. **Nothing here is live.**

## The answer

- **All three go in, with one change.** Taken as each part proposed them, the reef got about a stop too dark: the light part's weaker fill and half bounce
  already take the reef's water down 0.3 stop and its shaded coral a stop, and the tone part's exposure -0.75 then went on top. The coral's undersides went black
  (darkest 1% 0.0015, 2% of the window under 0.002 linear), the region the tone part had already rejected for a steeper toe.
  **So the reef gets its own exposure, -0.25** (`aq_level.REEF_EXPOSURE`). At -0.25 the water is much deeper than today (middle sRGB 38,151,195 -> 0,119,170;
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

Two patches beside this note, made against the working tree of 25 Dec 04:03 (`aq_tank_shell.py` with others' uncommitted edits as they stood then).
Both apply with `patch -p1` from the repo root, and the patched files compile and import with a stand-in `unreal`.

**`look-real-platform.patch`: the platform's, for the reef's lead. Apply together, rebuild the levels, then one restart of the service** (the reef's level and `day.yaml`'s
`built` must agree, or the service puts the old fill back live):

| file | change | from which part |
|---|---|---|
| `aquarium/unreal/Python/aq_quality.py` | `TONE = {"bloom_threshold": 1.0}`, `EXPOSURE = -0.75` | tone |
| `aquarium/unreal/Python/aq_level.py` | `import aq_quality`; `FILL` 0.30, `FILL_BELOW` sand at about 3%, `SUN_BOUNCE` 0.5, `below()`; **`REEF_EXPOSURE` -0.25**; `LOCAL` (detail 1.5, blend 0, bilateral); `post(st, exposure=None)` takes `aq_quality.EXPOSURE` unless given, and `**aq_quality.TONE, **LOCAL`; the reef's `build` calls `post(st, REEF_EXPOSURE)` | tone, light, local; **REEF_EXPOSURE and `post`'s argument are this note's** |
| `aquarium/unreal/Python/aq_open_water.py` | defaults `ambient` 0.30, `exposure` `aq_quality.EXPOSURE`, `below` black, `bounce` 0.5; the sun takes `bounce`, the sky light `below` | tone, light |
| `aquarium/unreal/Python/aq_tank_shell.py` | `FILL_LIGHT` 0.25 and `fill(rec, st)`: one sky light a level, lower half black; the shell's own `level()` calls it | light |
| `aquarium/unreal/Python/aq_scene.py` | `Scene.shells()` calls `aq_tank_shell.fill()` once | light |
| `aquarium/scene/day.yaml` | `built: sky.intensity` 0.30 (= `FILL`), **`built: exposure.bias` -0.25 (= `REEF_EXPOSURE`)** | light; **the exposure line is this note's** |

Why `built: exposure.bias` must change too (the tone part's diff left it at 0.0): the service asks the engine for its own values (`SMParams.cpp` 230 returns
the level's volume bias), and only when an engine does not answer does it take `built` from `day.yaml`. It then sends `built + the hour's offset` as the window's
`AutoExposureBias`, which overrides the level's bias (HDR constraint 3). Left at 0.0, an engine that does not answer would undo the reef's exposure live.

**`look-real-scenes.patch`: each scene's own, for its owner** (after the platform patch: they use `aq_level.below` and `aq_level.post`'s argument):

| file | owner | change |
|---|---|---|
| `aquarium/unreal/Python/aq_bigtank.py` | the big tank's lead | `BOUNCE` 0.5 (was 1.0); the sky light's lower half by `aq_level.below` (sand). Measured here for the first time (below) |

**Nothing for the cichlid or the jellies** (both tried, both dropped; numbers below):
- **Cichlid:** the tone part proposed that it take the shared post (`aq_level.post` before its own grade). Measured, that fights it. The shared post's manual exposure at
  bias 0 is already darker than the cichlid's own fixed histogram exposure (water behind the rocks 0.0066 -> 0.0020 linear, lit rock tops 0.37 -> 0.16). At -0.75 the tank goes dim:
  14.6 stops, rock tops 0.07, middle sRGB 0,3,20. So the cichlid keeps its own post and gets only the platform's tank fill (`aq_tank_shell.fill`, 0.25), which lifts
  its rock shade half a stop and harms nothing. Its real fault stays the water's own light (`Veil`), for its owner (light.md).
- **Jellies:** local exposure 1.5 changed nothing measurable (7.29 / 0.97 / 0.0018 before and after, mean 0.2 codes) and costs about 0.25 ms a window, so `aq_jellies.py`
  is left alone (the local part had proposed `**aq_level.LOCAL` in its post). They take no tone either: their own post, tone curve off (tone.md).

**Nothing for:** the open ocean (it sets its own `ambient` 0.65 and has no `exposure` of its own, so it takes the shared -0.75 and is otherwise unchanged).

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
with all three parts (exposure -0.25), 1920x1080 at 60 frames a second from the engine (job `25-041808-reef`, Movie Render Queue, half the lines), H.264.
The reef because it changes most visibly: the water goes from milky cyan to deeper blue, the coral gains shade, and the small fish stand out against the water.
The question: "Does the reef look more like real water, without going too dark?"

## How to repeat

- The jobs: `look-real/combined/add_jobs.py` (scratch); the hook is `aquarium/tools/look_tone_hook.py` (now also takes enum names and `sky_lower`).
- Measure: `python -m aquarium.tools.look_contrast PICTURE[::box]`; exposure sweeps and HDR: `python -m aquarium.tools.look_tone_sweep sweep EXR_DIR NAME --bias ... --hdr`.

## The exact diffs

`look-real-platform.patch`:

```diff
--- a/aquarium/unreal/Python/aq_quality.py
+++ b/aquarium/unreal/Python/aq_quality.py
@@ -12,6 +12,15 @@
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
+# Exposure bias that puts the middle water near 0.12 linear on the shared sun and sky (reef and open ocean measured, 25 Dec); a scene with its own light sets its own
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
+# The reef's own exposure, not the shared aq_quality.EXPOSURE (-0.75): FILL and SUN_BOUNCE above already take its water down a third of a stop and its
+# shaded coral a stop, and at -0.75 on top the coral's undersides went black (darkest 1% 0.0015, 2% of the window under 0.002 linear). At -0.25 the water is
+# deeper than before (middle sRGB 38,151,195 -> 0,119,170) and the coral modelled with colour in its shade; at -0.5 the coral starts to go muddy
+# (aquarium/handover/platform/look/README.md, 25 Dec, measured)
+REEF_EXPOSURE = -0.25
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
@@ -38,7 +39,10 @@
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
--- a/aquarium/unreal/Python/aq_tank_shell.py
+++ b/aquarium/unreal/Python/aq_tank_shell.py
@@ -46,6 +46,10 @@
 # it from bringing old frames back (r.TSR.Resurrection) and make it give up a pixel that changed sooner (mode 0). Laid beside a clip without them (24 Dec, 22:25) they
 # made no difference one can see; what cured the sparkle is in the shaders (Steady, and slope()'s B). Harmless, and nobody needs them.
 WATER_MOVES = {"r.TSR.Resurrection": 0, "r.TSR.ShadingRejection.Mode": 0}
+# The light from all round inside a tank (docs/AQUARIUM_PLATFORM.md, "Light and tone"; aquarium/handover/platform/look/light.md): weak, from above only.
+# Without it a rock's shade side has only Lumen's bounce. Cichlid, 25 Dec: at 0.25 the shaded rock (5th percentile) 0.0006 -> 0.0009 linear, lit tops +0.13 stops,
+# 11.15 -> 10.92 stops in all; at 0.6 the shade 0.0014 but the heap looks evenly lit. A record may give its own as "fill_light".
+FILL_LIGHT = 0.25
 
 les = lambda: unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)      # noqa: E731
 
@@ -276,6 +280,16 @@
     return made
 
 
+def fill(rec, st):
+    """The light from all round, once for the level (not once a TV): the reef's blue daylight map, nothing from below."""
+    sc = st.actor(unreal.SkyLight, "tank fill", (0, 0, 200)).get_component_by_class(unreal.SkyLightComponent)
+    setp(sc, mobility=unreal.ComponentMobility.MOVABLE, source_type=unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP, cubemap=eal.load_asset(ROOT + "/Tex/T_Sky"),
+         intensity=float(rec.get("fill_light", FILL_LIGHT)), volumetric_scattering_intensity=0.0, real_time_capture=False)
+    aq_level.below(sc, (0.0, 0.0, 0.0))
+    sc.recapture_sky()
+    return sc
+
+
 # ---------------------------------------------------------------- the shell's own level, and a picture of it
 
 def bring(only=()):
@@ -312,6 +326,7 @@
     st.acts.destroy_actors([a for a in st.acts.get_all_level_actors() if not isinstance(a, unreal.WorldSettings)])
     for sc in rec["screens"]:
         shell(rec, sc, st, standins=True)
+    fill(rec, st)
     aq_level.post(st)
     aq_level.camera(st, cam)
     if not les().save_current_level():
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
--- a/aquarium/scene/day.yaml
+++ b/aquarium/scene/day.yaml
@@ -40,10 +40,10 @@
   sun.shafts: 3.4
   sun.color: [1.0, 0.9301, 0.8469]
   sun.dir: [0.4997, 0.86603, 0.01745]
-  sky.intensity: 0.65
+  sky.intensity: 0.30                     # = aq_level.FILL (was 0.65; look/light.md)
   sky.color: [1.0, 1.0, 1.0]
   water.color: [1.0, 1.0, 1.0]
-  exposure.bias: 0.0
+  exposure.bias: -0.25                    # = aq_level.REEF_EXPOSURE (was 0.0; look/README.md): an engine that does not say its own gets this sent back
   mpc.Caustics: 1.0
   mpc.Rays: 1.0
 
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
```

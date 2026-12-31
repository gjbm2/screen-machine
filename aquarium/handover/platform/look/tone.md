# Light and tone: exposure and the tone curve for every scene, HDR-ready (25 Dec, 02:10 to 03:55)

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
The target and the tool are in `baseline.md` beside this note. This note covers exposure, the film curve, bloom, grain and local exposure:
what every scene shares and what each scene sets itself. **Nothing here is live.** The changes are proposed as a diff (at the end) for the keeper and the lead.

## The answer

- **Shared, for every level that takes the shared post volume (`aq_level.post`):** bloom threshold 1, and exposure bias -0.75.
  Both are post-process values held in a new `TONE` table and an `EXPOSURE` number in `aq_quality.py`.
- **The film curve stays the engine's own** (toe 0.55, slope 0.88, shoulder 0.26). Nothing goes to the lead's `grade.py`.
- **Nothing in `COMMON`, nothing in a record's `render:`, nothing in `PUT_BACK`.** No console variable improved the tone (list below).
  The post values live in each level, so they cannot leak to the next scene.
- **Per scene:**
  - Reef, open ocean, big tank: nothing of their own; they take the shared values.
  - Jellies: nothing. They keep their own post: tone curve off, and bloom is their glow.
  - Cichlid: does not take the shared post at all (below); its owner adds it and sets its exposure by measurement. **Not measured.**

## Before and after, in the engine, same frame

How the "after" pictures were made:
- Each pair comes from one queue job on the P4000, live settings, 2560x1440: the "before" as the level is today, the "after" with bloom threshold 1 and bias -0.75 put into the post volumes of the world that Movie Render Queue draws.
- The hook's report reads those values back.
- Exposure as the still had it: bias 0 before, -0.75 after; no service bias (the lead's HDR rule 3). The reef's day schedule adds nothing at noon.

The open ocean's and big tank's pairs both fall after the boat's import of 25 Dec. The reef's two "befores" (02:43 and 03:30) match the baseline to 0.01 stop.

| picture | 1-99 | 5-95 | local | darkest 1% | middle sRGB | warm | r/g 90 | meets |
|---|---|---|---|---|---|---|---|---|
| reef, before | 6.48 | 4.25 | 0.86 | 0.0084 | 38,151,195 | 0.57 | 0.988 | yes |
| reef, after | 7.64 | 4.88 | 0.99 | 0.0030 | 0,109,159 | 0.26 | 0.974 | yes |
| reef top half (water), before | 1.57 | 1.07 | 0.21 | 0.1645 | 56,161,198 | 0.49 | 0.166 | no |
| reef top half (water), after | 2.01 | 1.33 | 0.27 | 0.0742 | 1,119,163 | 0.02 | 0.024 | no (range, local, darkest) |
| open ocean L, before | 5.00 | 3.42 | 0.47 | 0.0242 | 0,142,156 | 0.09 | 0.093 | yes |
| open ocean L, after | 6.06 | 4.03 | 0.60 | 0.0095 | 0,100,114 | 0.01 | 0.000 | yes |
| open ocean L top half, before | 2.59 | 1.87 | 0.42 | 0.1379 | 16,161,173 | 0.21 | 0.168 | no |
| open ocean L top half, after | 3.61 | 2.55 | 0.58 | 0.0582 | 0,118,131 | 0.05 | 0.012 | **yes** |
| open ocean R, before | 5.05 | 3.45 | 0.51 | 0.0241 | 0,144,157 | 0.04 | 0.046 | yes |
| open ocean R, after | 6.15 | 4.05 | 0.64 | 0.0094 | 0,101,115 | 0.01 | 0.000 | yes |
| open ocean R top half, before | 3.11 | 1.91 | 0.45 | 0.0988 | 1,152,165 | 0.11 | 0.108 | no |
| open ocean R top half, after | 4.24 | 2.64 | 0.63 | 0.0393 | 0,110,123 | 0.05 | 0.003 | **yes** |
| big tank R (no animal), before | 3.57 | 2.30 | 0.38 | 0.0618 | 23,124,198 | 0.53 | 0.276 | no |
| big tank R, after | 4.53 | 2.86 | 0.48 | 0.0250 | 0,83,161 | 0.10 | 0.103 | **yes** |
| big tank R, 20-80% down, before | 2.60 | 1.66 | 0.25 | 0.0694 | 23,124,198 | 0.28 | 0.146 | no |
| big tank R, 20-80% down, after | 3.10 | 1.96 | 0.29 | 0.0282 | 0,83,161 | 0.00 | 0.004 | no (range, local) |
| jellies L, before | 7.29 | 4.60 | 0.97 | 0.0018 | 8,13,32 | 1.00 | 0.428 | yes |
| jellies L, bloom threshold 1 only | 7.43 | 4.61 | 0.98 | 0.0016 | 7,12,32 | 1.00 | 0.422 | yes |

By eye, beside the photographs in `C:\Users\Greg\Pictures\Big tank\reference\`:
- **Reef:** the milky pale cyan goes to a cleaner, deeper blue. The shafts read and the coral and sand stay bright. At -1.0 it starts to look dim; -0.75 is the choice.
- **Open ocean:** a deeper teal. The school separates from the water and the shafts are stronger. Its middle water (0,100,114) is now near Georgia's whale shark's (25,106,121).
- **Big tank:** the water goes deep navy, nearer Churaumi. The sand stays light and nothing is crushed.
- **Jellies:** no difference to be seen.

Sheets: `sheet_reef.jpg`, `sheet_ocean_bigtank.jpg` (its big tank pair is the discarded one, see "Method"), `sheet_bigtank.jpg`, `sheet_jellies.jpg`,
in `/tmp/claude-1000/s/881950641706/scratchpad/look-real/tone/` (scratch).

**What tone does not fix** (the light's and the materials' part of this work):
- **The water band still misses in the reef and the big tank** (local 0.27 and 0.29 against 0.45). Their water has little structure for a curve to stretch. Only light gives it: pools, shafts, a falling-off back.
- **Red goes with the exposure.** Reef water r/g 90th percentile fell from 0.166 to 0.024; the open ocean had 0.09 and now has 0; the big tank went from 0.276 to 0.103.
  The red channel there is small and sinks into the curve's toe. Red near the glass has to come from light and albedo, not from tone.
- **The big tank's rocks still read close to the water** (fill).

## Each setting tried or read, and what was kept

"Read" = read in the Unreal 5.9 source at `C:\Users\Greg\sm-aquarium\engines\UE_5.9`.

| setting | what it does (read) | with the lead's HDR | result | kept |
|---|---|---|---|---|
| exposure bias (manual exposure, already everywhere but the cichlid) | a plain gain before everything (`PostProcessTonemap.usf`: `SceneColor * GlobalExposure`) | carries: HDR takes the picture after exposure (`HDR_LinearNoToneCurve`) | -0.75: see the table. The water lands on the steeper part of the curve (its local slope is 1.3 output stops a stop at scene 0.2 and 1.56 at 0.1) | **yes, -0.75 shared** |
| `BloomThreshold` 1 (from -1) | at -1 the setup pass is skipped and the whole picture feeds bloom: a blurred copy of everything, at intensity/6 times the stage tints, is added back over the darks (`PostProcessing.cpp` 1550, `PostProcessBloomSetup.cpp` 254-270). At 1 a pixel blooms in proportion to (light - 1) / 2 | carries: bloom is added before the curve, and highlights over 1 are what HDR lengthens | reef at bias 0: darkest 1% 0.0081 to 0.0074, local 0.864 to 0.892, water band local 0.21 to 0.22. Open ocean L: 0.0241 to 0.0222, local 0.479 to 0.497. Jellies: no visible change | **yes, shared** (jellies keep their own) |
| steeper curve: `FilmToe` 0.60 / 0.65, `FilmSlope` 0.95 | raises the curve's dark-end slope from 1.70 to 2.01 (toe 0.62) and 1.83 (slope 0.95), with middle grey fixed (`TonemapCommon.ush` FilmToneMap, as grade.py copies it) | **does not carry by itself**: HDR leaves out the engine's curve and applies grade.py's copy, so any change must reach the lead | at bias -0.75: reef 8.2 to 9.3 stops and darkest 1% 0.0010 to 0.0021 (photographs 3.2 to 5.2 stops, 0.006 to 0.055). The coral shadows crush, and the water band gains only 0.02 to 0.04 local. By eye the same as -0.75 alone but with heavier shadows | **no**: harsher, not more real |
| `FilmShoulder`, `FilmWhiteClip` | the bright end | as above | not swept: highlights are not the fault, and HDR opens them anyway | no change |
| `FilmBlackClip` | lowers the toe's floor; above 0 it clips | as above | not tried: the darks are already deep enough after the exposure change | stays 0 |
| local exposure (`LocalExposureHighlight/ShadowContrastScale`, `DetailStrength`) | at their defaults (1, 1, 1) the pass does not run at all (`PostProcessing.cpp` 822). Contrast scales under 1 compress range; `DetailStrength` over 1 is an unsharp mask on log luminance before the curve | carries (before the curve, not clamped: the lead's HDR rule 2) | not tried here: it belongs to the local-contrast part of this work. Its cost on the 4060 is **not measured** | stays off |
| `r.TonemapperGamma` | replaces the sRGB output transfer with a plain gamma | none | the stream is tagged sRGB and `SMRgbToNv12.usf` expects display-encoded values, so it would make colours wrong. It is not a contrast control | **no** |
| `r.BackbufferQuantizationDitheringOverride` 8 | the engine's output dither at 1/255 instead of 1/1023 (the live target is 10 bit, `PostProcessTonemap.cpp` 930-960) | the engine turns it off for HDR outputs | not needed: the plug-in already dithers half an 8-bit code before NV12 (`SMRgbToNv12.usf`) | **no** |
| `FilmGrainIntensity` | in 5.9 a multiplicative grain on linear colour before the curve (`PostProcessTonemap.usf` 530) | carries | not tried. It does not move the contrast figures, and banding after HEVC was **not measured** (stills are not encoded) | stays 0 until a banding check on the live stream says otherwise |

## HDR

The lead's live HDR takes `SCS_FinalColorHDR`, the picture after exposure, bloom, local exposure and grading, and applies `grade.py`'s copy of the film curve.
- Both kept changes act before the curve, so they carry over by themselves. The film curve is unchanged, so nothing needs sending to the lead.
- The HDR figures, worked out from the same scene-linear frames with the lead's curve (white 203 nits, knee 0.6, peak 1000) and measured on display light.
  They are the same to the digit with `grade.py` as it was at 02:30 and as it is at 03:55, after the lead changed HDR to keep the SDR picture's colour:

| picture | HDR 1-99 | HDR local | HDR darkest 1% | brightest |
|---|---|---|---|---|
| reef, before | 6.68 | 0.87 | 0.0082 | 578 nits |
| reef, after | 7.62 | 0.99 | 0.0031 | 416 nits |
| open ocean L, before | 5.32 | 0.49 | 0.0243 | 389 nits |
| open ocean L, after | 6.09 | 0.60 | 0.0096 | 251 nits |
| open ocean R, before | 5.49 | 0.53 | 0.0241 | 436 nits |
| open ocean R, after | 6.24 | 0.64 | 0.0094 | 289 nits |

**For the lead:**
- The lower exposure also lowers the HDR highlights by 0.75 stop. The open ocean's brightest point is then 1.2 to 1.4 times SDR white.
- If the TVs' HDR should carry brighter surface shards, that is a matter for the lamps and the surface (more light over 1), not the exposure.
- The engine's own ST2084 output (`r.HDR.EnableHDROutput`) applies the film curve and then an "automatic HDR" remap (`PostProcessCombineLUTs.usf` 314-360). That remap is why the plan does not use it, and nothing here depends on it.

## The cichlid, read and checked

The cichlid's level makes its own grade volume ("cichlid grade", priority 1) in `dress()`. `aq_scene` adds the shared post only when a level has none, so the cichlid never gets it.
The hook's report from its PIE world shows a single volume, which overrides only colour saturation and contrast.
With this project's `r.DefaultFeature.AutoExposure=False` and `Bloom=False` (`SceneView.cpp` 2102-2118), the cichlid therefore runs:
- with **no bloom**;
- with a **fixed histogram exposure** (min and max brightness both 1);
- **not** with manual exposure at bias 0, as `baseline.md` assumed.

None of this pumps, but it is not the platform's setting.

**Proposed to its owner:** call `aq_level.post(st)` before `grade(st)` in `aq_cichlid.dress`, so the cichlid takes the shared tone. Then set its exposure by measurement in a scalar-aware grade (its `grade()` wraps every value in a `Vector4`).
Its real fault is light (water 0.0085 linear against rock tops of 0.21 to 0.32), which tone cannot fix. **Not measured:** the cichlid with the shared post.

## Other scenes

- Terrarium, planted, deep sea, penguins, goldfish, home reef, kelp and the tank shell get the shared values through `aq_level.post` or `aq_open_water`. **None of them was measured.** The platform check catches any for which -0.75 is wrong, and such a scene sets its own (`"exposure"` in its scene file for the open-water family; its own grade for the rest).
- **The reef's night:** `day.yaml`'s exposure column adds to the level's own bias, so nights also get 0.75 stop darker (night offset -1.1 becomes -1.85 in all). **Not measured.**
  To keep tonight's nights as they are, add +0.75 to the night rows (hours 0.0 and 4.4: -1.1 to -0.35; 5.4: -0.85 to -0.1). Whose call that is: the reef's lead.

## Method

- **Trying a post value without touching a level:** `aquarium/tools/look_tone_hook.py`. A job step `unreal_server py` arms it; when the scene's own still creates its MRQ executor, it puts the post values into the post volumes of the PIE world (the copy MRQ draws), never into the editor's level, and nothing is saved. With `exr=True` it also adds a scene-linear EXR (MRQ `disable_tone_curve`, the same picture HDR takes). It is one-shot: it disarms itself, expires after 5 minutes, and the job's last step disarms it again.
  **Arm it before the scene's `level` step:** the big tank's driver run with `--steps still` alone drew from another camera (a first pair, discarded).
- **Exposure and curve without the engine:** `aquarium/tools/look_tone_sweep.py` takes a scene-linear EXR, applies 2^bias and the engine's filmic curve (from the lead's `grade.py`, constants settable), and measures the result with `look_contrast`.
  Checked against the engine's own PNG of the same frame:
  - reef: mean 0.72 codes apart; 6.53 against 6.49 stops; local 0.864 against 0.861; darkest 1% 0.0081 against 0.0083;
  - open ocean L: 1.0 code apart; 5.01 against 5.00 stops; local 0.479 against 0.474.

  The in-engine "after" of the reef then matched the offline prediction: 7.64 against 7.60 stops, local 0.99 against 0.99, darkest 1% 0.0030 against 0.0031.
- **Sweeps** (scratch, `reef_sweep.jsonl`, `ocean_sweep.jsonl`): bias -1.25 to 0 by 0.25, toe 0.55 / 0.60 / 0.65, slope 0.88 / 0.95, with and without bloom threshold 1, whole window, top half and HDR.
- **Queue jobs:**
  - first round: `25-021243-{reef,open-ocean,jellies}`;
  - in-engine pairs: `25-033002-reef`, `25-032955-open-ocean`, `25-034606-big-tank`;
  - cichlid probe: `25-033050-cichlid`;
  - discarded big tank pair: `25-032955-big-tank`.

**Stills** (`C:\Users\Greg\sm-aquarium\renders\unreal\`):
- `look_tone_reef_{before,after}`
- `look_tone_ocean_{l,r}_{before,after}`
- `look_tone_bigtank_r_{before2,after2}`
- `look_tone_jellies_l_{p0,b1}`
- `look_tone_cichlid_l_probe`
- scene-linear EXR in `look_tone_{reef,ocean_l,ocean_r,jellies_l}_e0` (as is) and `_e1` (bloom threshold 1)

**Not measured:**
- HEVC banding, with or without grain;
- the cost of anything on the 4060 (bloom threshold adds the setup pass, size not measured);
- the reef's second window and its night;
- the cichlid with the shared post;
- every scene not yet live;
- anything on the live stream.

## The proposed change (diff against the tree of 25 Dec, 03:30)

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
@@ -3,6 +3,7 @@
 import math
 
 import unreal
+import aq_quality
 import aq_sea
 from aq_lib import MAT, ROOT, TEX, eal, log, setp
 
@@ -122,11 +123,11 @@
     pp = st.actor(unreal.PostProcessVolume, "grade")
     pp.set_editor_property("unbound", True)
     s = pp.get_editor_property("settings")
-    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=0.0,
+    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=aq_quality.EXPOSURE,
                      auto_exposure_apply_physical_camera_exposure=False, bloom_intensity=0.25, vignette_intensity=0.0,
                      motion_blur_amount=0.0, expand_gamut=0.0, blue_correction=0.0, film_grain_intensity=0.0, scene_fringe_intensity=0.0,
                      dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.LUMEN,
-                     reflection_method=unreal.ReflectionMethod.NONE).items():
+                     reflection_method=unreal.ReflectionMethod.NONE, **aq_quality.TONE).items():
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
@@ -38,7 +39,7 @@
-    "ambient": 0.65, "far": 45.0, "exposure": 0.0, "bloom": 0.25, "sea": {},
+    "ambient": 0.65, "far": 45.0, "exposure": aq_quality.EXPOSURE, "bloom": 0.25, "sea": {},
```

It goes live only when each level is built again and published (the lead), and the service needs no restart for it. The service reads `aq_quality.py`
only for `QUALITY` and `PUT_BACK`, so the new names do not reach it. `aquarium/tools/open_water.py` imports `aq_open_water` outside Unreal; `aq_quality` is plain data there too.

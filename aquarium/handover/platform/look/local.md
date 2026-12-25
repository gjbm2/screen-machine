# Local contrast: one pass for every scene (25 Dec, 02:10 to 03:30)

The owner, 25 Dec, 01:45: "if there is local contrast or hdr opportunity to improve realism across the board we should probably pursue that".
The keeper's part: a local-contrast pass every scene can use, HDR-ready. Before any of it: `baseline.md` (where each scene stands, and the tool).

## The answer

**Use the engine's own local exposure, detail only: `LocalExposureDetailStrength` 1.5, `LocalExposureBlurredLuminanceBlend` 0, contrast scales left
at 1, method Bilateral.** It goes in once, in the shared post volume (`aq_level.post`, which every scene but the jellies takes; the jellies' own
`post` too). The diff is at the end. No material is needed: the engine's pass *is* the scene-linear, before-the-curve, edge-guarded "clarity"
that was asked for, and it is in the tonemap pass, so the HDR route (`wip/hdr/PLAN.md`, `HDR_LinearNoToneCurve`) has it with no work.
Cost on the P4000: **+0.25 ms a window** at 2560x1440 (two windows live: about 0.5 ms a frame). The RTX 4060 is **not measured**.

**What it does, plainly: a small gain, not the cure.** At 1.5 the fish, the school, rock and coral texture are a little crisper and separate a little
more; no halos, no crunch, no "HDR look", nothing done to the dark water or the jellies. Side by side on a full frame at TV size it is hard to see.
It moves the numbers by 0.01 to 0.06 stops of local contrast. **The big tank's empty right window still fails** (local 0.38 to 0.40). The reef's
water half stays flat (local 0.21 to 0.24 against 0.45).

**Why no stronger setting.** Every setting that moves the numbers to the target fails by eye:
- **Blend above 0 brings in the engine's blurred luminance, a Gaussian of about 111 px sigma at 2560 wide.** That is the classic large-radius
  clarity. At 2.0 with blend 0.6 the reef's local contrast goes from 0.86 to 1.25 and its darkest 1% from 0.0083 to 0.0025. The ocean's bright
  surface patches are dimmed in blotches by up to 0.85 stops (`diff_ocean.png`, right). Coral crevices look over-processed.
- **A plain Gaussian base at the tool's own 128 px (offline)** gives the biggest numbers. The reef reaches 9.8 stops and darkest 1% 0.0011 at 2.0,
  with dark rings at the foot of the big tank's rocks (`cmp_halo_bigtank_r.png`, right). This is the pass that games the number.
- **Any local-contrast lift at all takes the haze off far things.** The far table coral of the reef reads closer at 2.0 (`cmp_halo_reef.png`).
  Real water lowers the contrast of what is far, and that is the depth cue. This caps the strength; 1.5 is where it is not yet seen.

**What the flat water needs is light, not post.** A local-contrast pass can only multiply the structure that is there. The reef's open water and
the big tank's empty middle have almost none: no pools, shafts or dark shapes at the 100 to 300 px scale where the photographs' 0.45 to 0.8 comes
from (lit rock beside shaded rock, dark animals against bright water). That is the light and tone parts' work (`docs/AQUARIUM_PLATFORM.md`,
"Light and tone").

## What the engine has (Unreal 5.9 source, read)

- **The formula** (`PostProcessHistogramCommon.ush`, `CalculateLogLocalExposure`): `log L' = middle + (base - middle) x contrast scale + (log L - base) x DetailStrength`,
  applied as one factor on R, G and B (hue kept) to scene-linear colour in the tonemap pass, before the film curve (`PostProcessTonemap.usf`, line 422;
  `FinalLinearColor = SceneColor x ... x LocalExposure`). Nothing is clamped. With both contrast scales at 1 the base terms cancel: only detail is lifted.
- **When it runs:** whenever a contrast scale or DetailStrength differs from 1 (`PostProcessing.cpp`, `bLocalExposureEnabled`), with manual exposure too.
  The project's defaults are 1 (`r.DefaultFeature.LocalExposure.*` not set; `Scene.cpp`), so today it is **off in every scene**. It is not a hidden cause of flatness.
- **The base:** a bilateral grid (`PostProcessHistogram.usf`, `BILATERAL_GRID`). Its input is the half-size scene colour. Tiles are 64 x 64 half-size pixels
  (128 px at 2560). It has 32 bins of log2 luminance over -8 to 4: the legacy range, because the project does not set
  `r.DefaultFeature.AutoExposure.ExtendDefaultLuminanceRange`. A bin is 0.39 stops wide. The grid is read trilinearly at each pixel's own luminance.
  So anything more than about half a stop from its surroundings stays in the base: edges and glints are kept, not haloed, and not lifted.
- **The blurred luminance** (only made when the blend is over 0) is log luminance of the downsample chain's mip 4, 1/32 of the picture. It is blurred with
  radius = width x `KernelSizePercent` / 200, weight exp(-16.7 (x/R)^2) (`PostProcessWeightedSampleSum.cpp`). At the default 50 % that is about 111 px sigma
  at 2560. At blend 0 the tonemapper reads a black texture in its place, so a pixel with no grid data takes 1.0 as its base. In the engine's stills at 1.5
  this touched 0.003 % (reef) to 0.011 % (ocean) of pixels by over half a stop. The ocean's brightest 0.01 % of sparkles rose by up to 0.78 stops: rare and not seen.
- **Live and HDR:** the plug-in's views blend the level's volumes (`SMView.cpp`, `StartFinalPostprocessSettings`), so the live picture takes the setting.
  The HDR route takes the tonemap pass's output with the film curve left out, so it carries the same lift. This holds the lead's constraint 2:
  scene-linear, before the curve, unclamped. No `Film*` value, blue correction or gamut setting changes (constraint 1).
- **A material instead:** a post-process material at "Before Tonemapping" sees one full-size scene colour and no mips. An edge-aware base over about 128 px
  would need dozens of taps a pixel, or passes of our own in the plug-in, and would shimmer as things move. The engine already builds both bases at small
  size for 0.25 ms. Offline, the ideal edge-aware material (a self-guided filter, `look_local.guided`) did no better: at 1.5 it gives about what the
  engine's grid gives at 2.0, with the same look (below). So no material was made. One thing a material could add that the engine's pass cannot: **weight the lift by nearness** (scene depth), so that
  far things keep their haze. Not tried.

## Measured

Engine stills: the shared queue, the build session on the P4000, live settings (quality laptop, 2560x1440; reef 50 % lines, open ocean and jellies all
lines with their own `render`). Local exposure was set in memory on the open level's post volumes just before each still, and put back after
(`look_local_ue.py` beside this note; nothing saved). Exposure: each post volume's own manual bias 0, not the service's `AutoExposureBias`.
Pictures: `C:\Users\Greg\sm-aquarium\renders\unreal\ll_<scene>[_l|_r]_<k100|k150|k200|k200b6>\0000.png`. Jobs: `25-021010-reef`,
`25-021009-open-ocean`, `25-021009-jellies`. The controls repeat the baseline (reef 6.48 / 0.86 against 6.47 / 0.86).

1-99 stops / local / darkest 1%, from off to DetailStrength 1.5, 2.0, and 2.0 with blend 0.6:

| picture | off | 1.5 | 2.0 | 2.0, blend 0.6 |
|---|---|---|---|---|
| reef, whole | 6.48 / 0.86 / 0.0083 | 6.51 / 0.87 / 0.0082 | 6.53 / 0.89 / 0.0082 | 8.45 / 1.25 / 0.0025 |
| reef, top half (water) | 1.57 / 0.21 / 0.164 | 1.70 / 0.24 / 0.157 | 1.84 / 0.27 / 0.149 | 2.26 / 0.32 / 0.126 |
| open ocean left, whole | 5.00 / 0.47 / 0.0242 | 5.04 / 0.50 / 0.0234 | 5.07 / 0.53 / 0.0230 | 5.80 / 0.72 / 0.0159 |
| open ocean left, top half | 2.59 / 0.42 / 0.138 | 2.62 / 0.44 / 0.135 | 2.70 / 0.46 / 0.128 | 3.38 / 0.62 / 0.089 |
| open ocean right, whole | 5.05 / 0.51 / 0.0241 | 5.11 / 0.53 / 0.0232 | 5.17 / 0.56 / 0.0222 | not made |
| jellies left | 7.29 / 0.97 / 0.0018 | 7.29 / 0.97 / 0.0018 | 7.31 / 0.97 / 0.0018 | 9.47 / 1.37 / 0.0013 |
| jellies right | 6.93 / 1.05 / 0.0018 | 6.95 / 1.05 / 0.0018 | 6.97 / 1.05 / 0.0018 | not made |

The scenes not drawn again, worked out offline with the engine's pass (`aquarium/tools/look_local.py`; against the engine's own stills above, reef and ocean, it agrees to
0.01 stop of local contrast at 1.5 and 2.0 and to 0.02 with blend 0.6), from the baseline stills:

| picture | off | 1.5 | 2.0 | 3.0 |
|---|---|---|---|---|
| big tank right (empty), whole | 3.57 / 0.38 / 0.0618 | 3.62 / 0.40 / 0.0597 | 3.68 / 0.42 / 0.0574 | 3.81 / 0.46 / 0.0528 |
| big tank right, 20-80 % down | 2.60 / 0.25 / 0.069 | 2.70 / 0.27 / 0.068 | 2.83 / 0.29 / 0.064 | 3.08 / 0.33 / 0.059 |
| big tank left (manta), whole | 4.47 / 0.54 / 0.0318 | 4.52 / 0.55 / 0.0311 | 4.57 / 0.58 / 0.0302 | 4.69 / 0.63 / 0.0282 |
| cichlid left, whole | 11.15 / 2.03 / 0.0003 | 11.06 / 2.03 / 0.0003 | 10.96 / 2.02 / 0.0003 | not made |

The alternatives, offline at 1.5 / 2.0 (whole local; water band local): the self-guided filter (r 96 px, eps 0.25 stops², detail under 0.03 stops left
alone), and a plain Gaussian at 128 px:

| picture | guided | plain Gaussian |
|---|---|---|
| reef | 0.92, 0.98; band 0.26, 0.31 | 1.19, 1.51 (9.8 stops, darkest 1% 0.0011); band 0.29, 0.36 |
| open ocean left | 0.56, 0.65; band 0.48, 0.55 | 0.67, 0.85; band 0.57, 0.72 |
| big tank right | 0.44, 0.50; band 0.30, 0.36 | 0.54, 0.69 (5.35 stops); band 0.35, 0.46 |

The guided filter at 1.5 lands about where the engine's pass lands at 2.0 (reef 0.92 against 0.89; ocean 0.56 against 0.53; big tank 0.44 against 0.42), with the same look: no halos, and the same loss of haze far off.

**Cost** (`25-023339-open-ocean`: the open ocean's left window, 2560x1440, all lines, 30-frame clips through the engine's own CSV profile, off / 1.5 / 1.5 with blend 0.6
in turn, twice; 33 drawn frames each): `GPU/PostProcessing` 0.596 and 0.595 ms off; 0.844 and 0.842 at 1.5 (**+0.248, +0.247 ms**); 0.885 and 0.883
with blend 0.6 (+0.289 both). Whole GPU frame 23.59 to 23.80 ms. The cost is per window, from the grid's pass on half-size colour; it does not depend
on the scene. **RTX 4060: not measured.**

## By eye

Pictures: `C:\Users\Greg\sm-aquarium\renders\look-local\`. `before_after_k150.jpg`: reef, ocean, jellies (engine) and big tank (offline), off on the left,
1.5 on the right. `diff_ocean.png`: the change in stops, mid grey is none (left 2.0, right 2.0 with blend 0.6). `cmp_halo_*.png`: off, guided 2.0,
plain Gaussian 2.0. `cmp_reef_four.jpg`: whole reef, off / 1.5 / 2.0 / 2.0 with blend 0.6.
- **1.5, blend 0:** slightly crisper fish and texture; the water's ripples a touch firmer; nothing new in the dark. More real by a little, never harsh.
- **2.0, blend 0:** the reef's open water starts to look mottled; far coral loses some haze. The limit.
- **Blend 0.6:** blotchy dimming of bright surface patches; coral crevices over-dark; far fish as crisp as near ones. Looks processed. Not wanted.
- **Plain Gaussian:** dark rings round rocks, crunchy rock. The video-game HDR look. Not wanted.

## The change (not applied: it touches files the build reads)

```diff
--- aquarium/unreal/Python/aq_level.py
+++ aquarium/unreal/Python/aq_level.py
@@ -118,6 +118,12 @@
     sc.recapture_sky()
 
 
+# Local contrast for every scene (look-real, 25 Dec; aquarium/handover/platform/look/local.md): the engine's own local exposure with its contrast
+# scales left at 1, so only detail is lifted: in the tonemap pass, on scene-linear light before the film curve, so the HDR picture has it too.
+# Blend 0: the base is the bilateral grid alone; the engine's blurred luminance (about 111 px at 2560) is a plain Gaussian and leaves halos.
+LOCAL = dict(local_exposure_method=unreal.LocalExposureMethod.BILATERAL, local_exposure_detail_strength=1.5, local_exposure_blurred_luminance_blend=0.0)
+
+
 def post(st):
     pp = st.actor(unreal.PostProcessVolume, "grade")
     pp.set_editor_property("unbound", True)
@@ -126,7 +132,7 @@
                      auto_exposure_apply_physical_camera_exposure=False, bloom_intensity=0.25, vignette_intensity=0.0,
                      motion_blur_amount=0.0, expand_gamut=0.0, blue_correction=0.0, film_grain_intensity=0.0, scene_fringe_intensity=0.0,
                      dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.LUMEN,
-                     reflection_method=unreal.ReflectionMethod.NONE).items():
+                     reflection_method=unreal.ReflectionMethod.NONE, **LOCAL).items():
         s.set_editor_property("override_" + k, True)
         s.set_editor_property(k, v)
     pp.set_editor_property("settings", s)
--- aquarium/unreal/Python/aq_jellies.py
+++ aquarium/unreal/Python/aq_jellies.py
@@ -212,7 +212,8 @@
-                     dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.NONE, reflection_method=unreal.ReflectionMethod.NONE).items():
+                     dynamic_global_illumination_method=unreal.DynamicGlobalIlluminationMethod.NONE, reflection_method=unreal.ReflectionMethod.NONE,
+                     **aq_level.LOCAL).items():
```

`aq_level.post` serves the reef (level build), the big tank, the open ocean and open water, the tank-shell scenes (cichlid and the rest) and
`aq_scene`'s default. The cichlid's and the big tank's own grades sit on top and do not touch local exposure. A level takes it at its next
`level` step and goes live at the next publish. A scene that must differ overrides the three keys on its own volume.

## How to repeat

- Offline, any still: `python -m aquarium.tools.look_local still.png out.png --detail 1.5 [--blend 0]`, then `python -m aquarium.tools.look_contrast out.png`.
  Heavy: through `aquarium/tools/builder_cpu.sh`. Tests: `aquarium/tools/tests/test_look_local.py`. My first emulation used the extended luminance
  range (1-stop bins) and overstated the engine twofold; the tool has the legacy range the project uses.
- In the engine: a step `scene_still ... --call "still=S and exec(open(r'C:/Users/Greg/sm-aquarium/assets/look-local/look_local_ue.py').read(), {'__name__': 'll', 'DO': 'le(1.5, 0.0)'}) or aq_<scene>.still(...)"`;
  for the reef, `unreal_server py "exec(...'le(1.5, 0.0)'...)"` before `unreal_server render`, and `'back()'` after. A copy of that script is beside this note.

## Not measured

The RTX 4060's cost; anything through HEVC or on the live stream; the HDR picture itself (no HDR frames were made with it on); a moving clip (the
grid is rebuilt every frame from the frame itself, so no lag is expected, but shimmer of fine detail in motion was not looked at); the big tank, cichlid
and other scenes in the engine (offline only); depth-weighted local contrast.

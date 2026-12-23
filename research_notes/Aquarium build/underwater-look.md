# Underwater look in Unreal 5.9: fog maths, caustics, surface, materials, grade, cost

23 Dec 2026. Source read: UE 5.9.0, CL 61469031. No engine or GPU run was made for this note; the GPU timings are read from CSVs another session had already captured.

Path shorthand, under `C:/Program Files/Epic Games/UE_5.9/Engine/`: `S/` = `Shaders/Private/`, `R/` = `Source/Runtime/Renderer/Private/`, `E/` = `Source/Runtime/Engine/`.
Marks: **VERIFIED** = read in source, log or file. **MEASURED** = from the bench CSVs. **REPORTED** = web. **DERIVED** = arithmetic on verified facts. **GUESS** = judgement, to be tuned by eye.

---

## 0. Read this first

1. **Every Unreal picture made up to 13:57 on 23 Dec was SM5, with Lumen, Nanite and virtual shadow maps silently off.** VERIFIED: all `Aquarium/Saved/Logs/*.log` say `PCD3D_SM5`; `DoesPlatformSupportLumenGI` needs SM6 on D3D (`Source/Runtime/RenderCore/Private/RenderUtils.cpp:2807-2810`). `DefaultEngine.ini` gained `PCD3D_SM6` at 13:58:48. So n1, s1 and s2 say nothing about the final look, and nothing should be tuned against them. Re-render first. Have the render server refuse to start if the RHI feature level is not SM6.
2. **The green was a red/blue swap** in `unreal.Color(...)` positional arguments. It hit both the sun colour and the fog albedo. VERIFIED: n1 (before the fix) is green, s1/s2 (after) are cyan. Always pass `r=, g=, b=` by name.
3. **It is still milky with no shafts.** The main cause is the albedo, not the density (section 1.3).
4. **On the laptop, 4K60 is not there yet.** MEASURED 28.7 ms GPU at 1080p internal to 4K output, SM6, Epic settings, on a scene of ~500 instances (section 9). A settings-only route lands at about 17 ms (GUESS), before the finished reef, post and encoding are added.

---

## 1. The exact fog relation

### 1.1 Settings to units (VERIFIED)

| Quantity | Relation | Where |
|---|---|---|
| Density | `D = FogDensity / 1000` per cm; FogDensity clamped 0..10 | `R/SceneCore.cpp:405`, `ExponentialHeightFogComponent.cpp:245` |
| Height falloff | `F = FogHeightFalloff / 1000`; `D(z) = D * exp2(-F * (z - height))` | `SceneCore.cpp:406`, `S/VolumetricFog.usf:140-142` |
| Volumetric extinction | `sigma_t = 0.5 * D(z) * ExtinctionScale` [1/cm]. **One float, not RGB** | `VolumetricFog.usf:146-149` |
| Scattering | `sigma_s = Albedo_rgb * sigma_t` | `VolumetricFog.usf:151` |
| Albedo | `FColor` (sRGB, 8 bit) decoded to linear | `SceneCore.cpp:420` |
| Phase g | clamped to +/-0.99 | `SceneCore.cpp:419` |
| Phase | Henyey-Greenstein, normalised (includes 1/4pi) | `S/ParticipatingMediaCommon.ush:92-99` |
| Emissive | value / 10000, not scaled by density. With `r.SupportExpFogMatchesVolumetricFog=1`: no /10000, multiplied by density | `SceneCore.cpp:423-429`, `VolumetricFog.usf:262-266` |
| Far limit | StartDistance + VolumetricFogDistance, cm | `SceneCore.cpp:431` |

Working formula:

    FogDensity = 20 * sigma_t[1/m] / ExtinctionScale        (0.115/m -> 2.3;  0.07/m -> 1.4)

`aq_scene.py:339` (`sigma/100*1000*2`) is right.

`FogHeightFalloff = 0.001` is F = 1e-6/cm: a 0.07% change over 10 m. Uniform.

### 1.2 In-scattering (VERIFIED)

Per froxel, `VolumetricFog.usf:1017`:

    L_sun = SunColour*lux * VolumetricScatteringIntensity * LightFunction * Shadow * HG(g, angle)

plus sky, plus local lights. Integration is energy conserving (1266), so along a ray in uniform water

    S(d) = L_inf * (1 - exp(-sigma_t d)),     L_inf = albedo * (E_sun * LF * p(theta) + sky)

**L_inf does not contain the density.** Density sets how soon the veil arrives; albedo sets how bright it is.

Phase values (DERIVED), 1/sr, by angle between the view ray and the direction to the sun:

| g | 10 | 20 | 38 | 55 | 70 | 90 | 120 | 150 deg |
|---|---|---|---|---|---|---|---|---|
| 0 | .080 | .080 | .080 | .080 | .080 | .080 | .080 | .080 |
| 0.5 | .437 | .345 | .190 | .107 | .069 | .043 | .026 | .019 |
| 0.6 | .677 | .455 | .191 | .093 | .055 | .032 | .019 | .014 |
| 0.7 | 1.09 | .557 | .169 | .071 | .040 | .022 | .013 | .009 |
| 0.82 | 1.90 | .548 | .111 | .042 | .022 | .012 | .007 | .005 |

At g = 0.82 shafts only exist when looking near the sun. For shafts across the frame use 0.55-0.65 (GUESS). Real sea water is far more forward-peaked than any single HG lobe.

**Sky term, Lumen on** (`VolumetricFog.usf:1032-1040`): taken from the Lumen translucency GI volume. A uniform radiance L gives 0.886 L (DERIVED from the SH constants). **`SkyLight.VolumetricScatteringIntensity` is not read on this path.** It is read only in the `!bLumenGI` branch (1044-1070). So `sky_scatter` in the manifest works on SM5 and does nothing on SM6. Turn ambient haze with the sky-light intensity or the albedo.

### 1.3 Why the picture is milky

Albedo is [0.1, 0.55, 1.0]: a blue single-scattering albedo of 1.0 is water that absorbs no blue at all. Together with an ambient that is itself blue, the far water ends as bright as lit sand. Starting albedo **[0.015, 0.14, 0.30] linear = sRGB8 (33, 105, 149)** (GUESS).

With that, sun pi*(0.55, 0.9, 1.0), mean LF folded in, ambient (.02, .10, .12), g 0.6 (DERIVED), L_inf is:

| angle to sun | R | G | B |
|---|---|---|---|
| 38 | .005 | .088 | .212 |
| 55 | .003 | .049 | .119 |
| 120 | .001 | .020 | .049 |

Target: open water at roughly 0.05-0.15 of sunlit sand, with a clear gradient from the sun side to the far side.

**Open point.** Inverting n1's tone curve gave open water 3-4 times brighter than this formula predicts, as if the light function were 1 in the fog. I did not find the cause in source. Ruled out by reading: the white fallback texture (used only when no light function is set; caustics do show on the sand, so the material compiled), the distance fade to `disabled_brightness` (the evaluation plane is ~50-80 m away, the fade starts at 800 m), and MegaLights (off). My prediction also assumed Lumen, and that render had none. So do this on SM6, one variable at a time, on a small frame:

1. Sun only, no light function, sky light 0. Open water must equal `albedo * E * p(theta)`.
2. Light function constant 0.25. Open water must fall by exactly 4.
3. Sky light only. Open water near `albedo * 0.886 * mean radiance`.

If step 2 fails, the light function is not reaching the fog; use the atlas route (section 3.3).

### 1.4 Beyond the volume, and inside reflections (VERIFIED)

- Past VolumetricFogDistance the **analytic height fog** takes over. Its transmittance is `exp2(-ln2 * D * L)` = `exp(-0.4805 D L)` against the volume's `exp(-0.5 D L)` (`S/HeightFogCommon.ush:208-215, 315, 392`): near enough. Its colour is `FogInscatteringLuminance`, unrelated to the volumetric albedo.
- **Lumen reflections fog the reflected ray with the height fog, never the volumetric fog** (`S/Lumen/LumenTracingCommon.ush:131-155`, `S/Lumen/LumenReflectionTracing.usf:669, 873`; `r.Lumen.HeightFog=1`). The mirrored reef in the surface therefore takes its haze from `far_colour`. If that does not match, the ceiling of the tank is the wrong colour.
- Fix: `r.SupportExpFogMatchesVolumetricFog=1` (project setting, restart, `E/Classes/Engine/RendererSettings.h:1058`). The height fog then uses the volumetric albedo and HG phase (`R/FogRendering.cpp:468-476`). Its sun part comes only from an *atmosphere sun light* (`HeightFogCommon.ush:329-357`), so set `atmosphere_sun_light=True`. Otherwise set `FogInscatteringLuminance` by hand to the measured L_inf in the main view direction.

### 1.5 Grid, shadows, history (VERIFIED unless marked)

- Froxel grid XY = **internal** view size / `GridPixelSize` (`R/VolumetricFog.cpp:1515`). The setting is in internal pixels, so TSR makes it cheaper.
- Slice depth at 40 m range (DERIVED), cm thick at 3 / 10 / 20 m: 64 slices 35 / 50 / 72; 96 slices 18 / 34 / 56; 128 slices 12 / 27 / 49.
- Counts at 1080p internal: 8/128 = 4.15 M, 12/96 = 1.38 M, 16/64 = 0.52 M.
- Only one directional light reaches the fog with a light function and shadows: the forward-selected one (`VolumetricFog.cpp:1709-1719`). VSM is sampled once per froxel, jittered (`VolumetricFog.usf:983-988`).
- Small dynamic casters under 16 px are dropped from coarse VSM pages (`r.Shadow.Virtual.NonNanite.CoarsePagePixelThresholdDynamic`), so a shoal may cast on sand but not into the fog.
- `r.VolumetricFog.HistoryWeight` 0.9 is a per-frame blend: 158 ms time constant at 60 fps. How much flicker gets through (DERIVED):

| weight | time constant | 0.5 Hz | 1 Hz | 2 Hz | 4 Hz |
|---|---|---|---|---|---|
| 0.95 | 325 ms | .70 | .44 | .24 | .12 |
| 0.9 | 158 ms | .90 | .71 | .45 | .25 |
| **0.8** | 75 ms | .97 | .91 | .73 | .47 |
| 0.7 | 47 ms | .99 | .96 | .86 | .65 |

  Use 0.8. Lower shows jitter noise. These hold per *rendered* frame, so shafts smear more if the frame rate falls.
- `r.VolumetricFog.Filtering.Quality` (0 trilinear, 1 bicubic, 2 tricubic; `FogRendering.cpp:79`): use 1 to hide the grid.
- **Project ini outranks scalability.** VERIFIED in `bench_sm6.log`: "Setting ... 'SetByScalability' was ignored as it is lower priority". While `GridPixelSize`/`GridSizeZ` sit in `[/Script/Engine.RendererSettings]`, `sg.ShadowQuality` cannot change them.

---

## 2. Red dies first

The engine's fog has one extinction for all colours, and it is composited before any hook we own (translucency and post both run after it; no view-extension point between fog lighting and fog composite). A post-process multiply by `exp(-extra*d)`, which is what `water.hlsl` does, also removes red from the in-scattered light, which has not travelled that path.

**Do it in the materials. It is exact for this model and adds no full-screen pass:**

    fog sigma  = smallest band (blue)
    view path  : surface_out_c *= exp(-(sigma_c - sigma_fog) * camera_distance)
    sun path   : surface_out_c *= exp(-K_c * (depth_below_surface / cos(sun refracted) - reference))
    result     : C_c = S_c + T_fog * L_c * exp(-(sigma_c - sigma_fog) * d)

One shared function in `common.hlsl`, applied to BaseColor, Specular and Emissive in every reef, fish, sand and particle material. Skip the sun-path term in anything Lumen already lights from a tinted source, or it counts twice. One side effect: Lumen's surface cache is captured from other cameras, so the camera-distance term must not run there, or reflections and bounce get the wrong tint. Check how the camera position resolves in the card-capture pass; if it is wrong, gate the term on that pass (not checked in source).

Dead ends: a volume-domain box material can give RGB *scattering* that varies with depth (`S/VolumetricFogVoxelization.usf:310-360`), but its extinction is mono too. It is useful for one thing: making in-scatter bluer and dimmer with depth.

Physics to steer by:
- Pure water absorption, 1/m (REPORTED, Pope & Fry 1997, https://omlc.org/spectra/water/data/pope97.txt): 450 nm .0092, 500 .0204, 550 .0565, 600 .222, 650 .340.
- Loss along the view path and backscatter do not share one coefficient (REPORTED, Akkaynak & Treibitz, CVPR 2018, https://openaccess.thecvf.com/content_cvpr_2018/papers/Akkaynak_A_Revised_Underwater_CVPR_2018_paper.pdf). Separate knobs for haze and absorption are physically fair, not a cheat.

---

## 3. Caustics

### 3.1 What the engine does with a light function (VERIFIED)

- Output is clamped 0..1 and grey on the ordinary path: a full-screen pass per light (`S/LightFunctionPixelShader.usf`), stored in 8 bits.
- For fog it is drawn separately into one 2D `PF_G8` texture (`R/VolumetricFogLightFunction.cpp:205`), at a **single plane far down the sun's ray** (`S/VolumetricFogLightFunction.usf`, `Depth = 0.000001`; at least 50 m, `R/ShadowSetup.cpp:1682-1684`).
- So `hdepth` in our `common.hlsl` is meaningless in fog: `soft` sits at its cap of 3.0. The pattern still lines up, because the projection follows the sun, but only `ray_mask` can make shafts.
- Resolution is `max axis * grid * r.VolumetricFog.LightFunction.DirectionalLightSupersampleScale` (2.0): about 480 texels over ~60 m, **~12 cm per texel** at 1080p/8 px. Keep shaft features at 0.5 m or wider. Scale 4 costs little.
- The window is centred on the **camera**, not the frustum: the matrix is in shadow-translated space but is fed view-translated positions (compare `ShadowSetupMobile.cpp`, which adds `-PreShadowTranslation` back). Radius is about 0.72 x fog range at 60 deg FOV (~29 m for 40 m), then the texture clamps and streaks. At sigma 0.07 the leftover is ~13%: minor. Seen by reading, not by test.

### 3.2 Our numbers

- `caustic_tile.png` after `min` and square: mean 0.227, peak/mean 4.38. Carried at 1/4 it clips 0.6% of area and 0.18% of energy. Carried at **1/6 with the sun x6** it never clips.
- `ray_mask` divides by 0.442; the measured mean of that product is 0.318. Its mean is therefore ~0.80, not 1. Fix the constant.
- Epic's own caustics light function uses the same normalise-and-boost trick (VERIFIED, note text inside `Plugins/Experimental/Water/Content` `M_Caustics_LightFunction_Sun`).

### 3.3 Three routes

| | Light function, world position (now) | **Light function atlas** | Material side |
|---|---|---|---|
| Colour fringes | no | **yes**, with `r.LightFunctionAtlas.Format` = RGB | yes |
| In fog | separate G8 texture | same tile | no |
| In Lumen bounce | no | yes (`r.Lumen.UsesLightFunctionAtlas=1`) | only if emissive |
| Sharpness by depth | yes on surfaces | no, one tile | yes |
| Shadowed by objects | yes | yes | no: lights shaded undersides |
| Cost | full-screen pass, ~8 taps/px | 1 tap/px | taps in every material |

Atlas facts (VERIFIED): `R/LightFunctionAtlas.cpp:56-76` (`SlotResolution` 128, `Size` 4); RGB via `COLORED_LIGHT_FUNCTION_ATLAS` (`S/LightFunctionAtlas/LightFunctionAtlasCommon.usf:21,72`), stored as a square root in 8 bits; directional UV = `frac(position / LightFunctionScale)` (145), so the material must be one tile in TexCoord. A material that uses world position is not compatible (`HLSLMaterialTranslator.cpp:1792`) unless `force_compatible_with_light_function_atlas` is set. No mips: distant sparkle is left to TSR.
The colour reaches fog too on this path (`VolumetricFog.usf:771-780`); the fallback texture is `.x` only (788).

**Recommendation.** Ship the present route with the constants fixed. Then try the atlas: one 8.8 m tile (4 x 4 of the 2.2 m caustic, times the shaft pattern, everything periodic in 8.8 m), `SlotResolution=2048`, `Size=2`, format RGB, small red/blue UV offsets. 2048 over 8.8 m is 0.43 cm per texel. It is the only route that gives colour, one pattern for sand and shafts, and caustic light in Lumen. If the fog calibration in 1.3 fails, do this first.

Prior art: 80.lv's UE5 breakdown uses a caustic light function on a cyan sun, R/G offset for dispersion, dense blue height fog, and a post stack of fringe, bloom, dirt mask, vignette (REPORTED, https://80.lv/articles/look-how-you-can-set-up-underwater-lighting-in-unreal-engine-5).

---

## 4. Shafts that shimmer

Shaft contrast at a point is `(LF max - LF min) * p(theta) * E` against ambient. In order of effect:

1. Keep the sun forward of the lens. The present set-up is already right: elevation 60, azimuth 15 deg off the view axis, 56 deg from the view direction (DERIVED from `scene_ue.json`). Any second screen looking away from the sun will show far weaker shafts (p(120) is a fifth of p(55) at g 0.6).
2. g 0.55-0.65.
3. Shaft pattern: two counter-drifting layers, features 0.5-1.5 m, squared for gaps between beams. Drift 0.1-0.25 m/s, with an amplitude breath at 0.2-0.6 Hz. Both pass the history filter at 0.8.
4. Lower ambient haze, so gaps go dark.
5. Real gaps from geometry: a big fish or an arch crossing the light gives moving shadow shafts through VSM for free.

---

## 5. The surface from below

- **Single Layer Water is out.** `CameraIsUnderWater = false` is hard-coded in `S/SingleLayerWaterComposite.usf:69` and `S/BasePassPixelShader.usf:1730`. The Water plugin's underwater look is a post-process material (`M_UnderWater_PostProcess_Volume`: absorption, scattering, Schlick phase, water-line mask), not the water surface.
- **Translucent is out** for this: front-layer Lumen reflections cost more, and it lands after the fog.
- **Keep the opaque plane**: metallic 1, base colour = Fresnel reflectance, emissive = transmitted sky and sun inside the Snell window. Critical angle at n 1.33 is 48.6 deg; the window is a 97 deg cone overhead. Outside it reflectance is 1, and Lumen reflects the reef.
- The window starts 41 deg above the horizon. A 60 deg wide 16:9 frame pitched up 5 deg stops at about 23, so the window is out of shot except in wave facets. What is seen is total internal reflection, so **the mirrored reef, broken by waves, is the surface**. Slope noise matters more than sky.
- Normals: the four travelling waves, plus two drifting ripple normal maps at 0.3 and 0.1 m, faded out with distance so TSR does not boil. Roughness 0.03 near to 0.12 far.
- Keep `cast_shadow` off and leave it out of the distance field.
- **Cost: Lumen reflections are the largest pass in the frame, 9.0 ms MEASURED** at Epic (`DownsampleFactor=1`). `sg.ReflectionQuality 2` sets 2, a quarter of the rays (`Config/BaseScalability.ini:559-567`). Set `LumenMaxRoughnessToTraceReflections` to ~0.15 in the post volume so that only the surface and wet highlights trace.
- Fallback if still too dear: reflections off on the surface; reflect a blurred low-resolution capture of the reef, refreshed every few frames. Waves hide the error (GUESS ~0.5-1 ms).

---

## 6. Marine snow and bubbles

- Niagara: no general emitter-authoring API is exposed to Python. Two workable ways: duplicate a shipped template (`/Niagara/DefaultAssets/Templates/Emitters/HangingParticulates` exists) and set user parameters; or the `CascadeToNiagaraConverter` plugin, whose Blueprint library builds systems and stacks (`GraphUtilitiesAdapterLibrary.h:953+`). Both VERIFIED as present, neither tried.
- **Recommended: no Niagara.** One merged mesh of ~6,000 quads with a WPO Custom node: hash per quad, `frac((seed + drift*t - camera)/box)*box` wraps an 8 x 5 x 8 m box round the camera, billboard, fade at 0.25 m and at the box edge. Deterministic from `Time`, so two views agree; make the box follow the world centre, not each camera, when two views share it.
- Snow must be **lit by the sun through the light function**, or it glows in shade. Masked or additive unlit with brightness = shaft pattern x sun x HG is cheap and convincing. Size 0.5-3 mm, a few at 5 mm; drift 1-3 cm/s plus a slow swirl; 100-300 visible. Restraint.
- Bubbles: instanced low-poly spheres from the plugin. Rise 20-30 cm/s for 2-10 mm, wobble 3-6 Hz, opaque mirror-like with a bright rim. Rare events.

---

## 7. Materials

- **Substrate is off here.** `r.Substrate` defaults to 0 (`RenderUtils.cpp:2238-2262`); only new projects made from the 5.7+ templates turn it on, and our ini does not. It is scriptable (`MP_FRONT_MATERIAL`; Slab exposes F0, F90, SSS MFP; `UMaterialExpressionSubstrateThinFilm`, `E/Public/Materials/MaterialExpressionSubstrate.h:275, 1464`), but F90 and thin film need the dearer adaptive G-buffer. Leave it off for scene one.
- Coral: `MSM_SUBSURFACE` for fleshy, `MSM_TWO_SIDED_FOLIAGE` for sea fans, thin plates and anemone (`S/ShadingModels.ush:846,1154`). Subsurface colour = saturated base x 0.3-0.5.
- Wet look: under water there is no wet gloss. The water-to-tissue index step is tiny, so **Specular 0.1-0.2, roughness 0.5-0.7** for coral. A plastic look comes from leaving Specular at 0.5. (DERIVED from Fresnel: n 1.40 in 1.33 gives F0 ~0.0007, against 0.04 in air.)
- Fish: guanine flank mirrors are the exception. Metallic 0.5-0.8 on the flank by mask, roughness 0.25-0.35, darker back, pale belly. Iridescence by a Custom node: hue shift with `dot(N,V)` into base colour, 10-20% strength.
- Fins: two-sided foliage, opacity mask or dithered, lit from behind by the sun.
- Living colour: a little emissive on fluorescent green/orange coral (0.02-0.05 of sunlit white) is real behaviour in blue light and restores colour that absorption removes.

---

## 8. Camera and grade

- `water.hlsl` replaces the engine tonemapper, which also drops bloom composite, grading, grain and fringe. Go back to the engine's: delete the material, use `AEM_Manual`, no physical camera, bias in stops. With `r.EyeAdaptation.LensAttenuation` 0.78, bias 0 means exposure 1 (`R/PostProcess/PostProcessEyeAdaptation.cpp:106-110, 627-628`); the present x1.6 is **bias +0.68**.
- Fixed exposure, never auto: two screens must match.
- Underwater footage has raised blacks from haze (the fog does it), soft highlights, low global contrast, and white balance pulled part-way back to warm. Do the balance with `WhiteTemp` ~7500-8000 or red gain 1.1-1.2; not fully, or the water goes grey.
- Bloom stands in for forward scatter, so it is worth its cost. Keep it broad and weak.
- DOF: wide lens, near focus at the hero fish, barely visible.
- Fog Screen Space Scattering (`bEnableFSSS`, new and experimental, needs `r.Fog.SeparateComposition=-1` and effects quality 3) blurs distant objects as scattering does. Try it after the frame time is safe.

---

## 9. Cost, measured

RTX PRO 1000 laptop, SM6, 1080p internal to 4K, all `sg.*` = 3 except anti-aliasing 1, Development `-game`, median of the last 200 of 420 frames. MEASURED from `bench_sm6.csv`. ~500 instances, so far lighter than a finished reef. Caveats: a ~20 s run, not thermally settled; Lumen probe gather reads only 0.21 ms, which looks too low, so async or still-warming work may be hidden.

| Pass | Measured ms | Laptop setting | Expected ms (GUESS, scaled) |
|---|---|---|---|
| Lumen reflections | **8.97** | ReflectionQuality 2, max roughness 0.15 | 2.5-3.5 |
| TSR to 4K | **4.51** | AntiAliasingQuality 1 (already) | 4.5 |
| Volumetric fog 8/128 | **4.05** | 12/96 (or 16/64) | 1.4 (0.6) |
| Shadow depths (VSM) | 2.68 | ShadowQuality 2 | 1.5-2 |
| Deferred lighting | 1.89 | GI 2 | 1.5-1.9 |
| Shadow projection | 1.36 | ShadowQuality 2 | 0.8 |
| Lights, incl. light function pass | 1.11 | atlas | 0.6-0.8 |
| Post | 0.67 | + bloom, DOF, grade | 1.2-1.5 |
| Base, Nanite, prepass, velocity, other | ~2.7 | | 3-4 with a full reef |
| **GPU total** | **28.7** | | **~17-20** |

Other measured points (SM5, so no Lumen; use only for TSR): TSR **15.7 ms** at AntiAliasingQuality 3 (history 200%) against **5.5 ms** at 1. The default Epic TSR alone loses 60 fps. Epic's published console figure of 1.5-3.1 ms for 1080p to 4K (REPORTED, https://forums.unrealengine.com/t/tsr-feedback-thread/883977) does not transfer to this card.

GPU memory: 3.6 GB used of a 7.1 GB budget with this small scene (MEASURED). NVDEC and the rest of stream_service share the card on the laptop.

Epic budgets 4 ms for Lumen GI + reflections at High and 1080p internal on consoles (REPORTED, https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-performance-guide-for-unreal-engine).

**Reading.** 1080p internal to 4K60 is borderline on the laptop; 1440p internal is not plausible (everything but TSR grows 1.78x). Levers, in order: (a) output **1440p or 1800p** and let the receiver scale, since TSR cost follows output pixels; (b) screen percentage 42-45; (c) fog 16/64; (d) `sg.GlobalIlluminationQuality 1` (irradiance field gather, no Lumen reflections) with the captured-reflection surface; (e) DLSS in place of TSR: the plugin is not in this engine install, its cost here is unknown. Two views roughly double everything except shadows and the Lumen scene: on the laptop, two views means 1080p each. Two 4K views belong on PC22, untested.

### Settings block for the laptop profile

```
; Move r.VolumetricFog.Grid* OUT of DefaultEngine.ini, or these are ignored
sg.ResolutionQuality 50
sg.AntiAliasingQuality 1
sg.GlobalIlluminationQuality 2
sg.ReflectionQuality 2
sg.ShadowQuality 2
sg.PostProcessQuality 2
sg.EffectsQuality 2
sg.TextureQuality 2
sg.ShadingQuality 2
; after the sg.* lines:
r.VolumetricFog 1
r.VolumetricFog.GridPixelSize 12
r.VolumetricFog.GridSizeZ 96
r.VolumetricFog.HistoryWeight 0.8
r.VolumetricFog.Filtering.Quality 1
r.VolumetricFog.LightFunction.DirectionalLightSupersampleScale 4
r.TSR.History.ScreenPercentage 100
```

PC22 / beauty: GI 3, reflections 3 if it fits, fog 8/128, AntiAliasingQuality 2. Never AntiAliasingQuality 3 live.

---

## 10. Starting values

| Parameter | Now | Start with | Unit | Basis |
|---|---|---|---|---|
| Fog sigma_t | 0.115 | **0.07** (FogDensity 1.4) | 1/m | GUESS; clear reef, ~40 m sight |
| Fog albedo, linear | .1 .55 1.0 | **.015 .14 .30** = `Color(r=33,g=105,b=149)` | - | section 1.3 |
| Phase g | 0.82 | **0.6** | - | section 1.2 |
| VolumetricFogDistance | 4000 | 4000 | cm | 6% left at 40 m |
| Extinction scale / falloff | 1 / .001 | keep | - | |
| Matched height fog | off | `r.SupportExpFogMatchesVolumetricFog=1` + atmosphere sun | - | section 1.4 |
| View-path sigma RGB | .42 .13 .10 | **.36 .10 .07** | 1/m | blue = fog sigma |
| Sun-path K RGB | .40 .08 .05 | **.35 .07 .04** | 1/m | Pope & Fry + a little |
| Sun | pi x 4 | pi x 6, light function /6 | lux-like | no clipping |
| Sun colour | (95,209,220) sRGB | near white; let K tint it | - | avoids double tint |
| Sun direction | elev 60, azimuth 15 off axis | keep | deg | already good for shafts |
| Source angle | 0.53 | 1-2 | deg | waves blur shadows |
| Caustic tile / shaft tile | 2.2 / 9 | 2.2 / 8.8 | m | periodic together |
| Shaft feature / drift | - | 0.5-1.5 m / 0.1-0.25 m/s | | above 12 cm texel |
| `ray_mask` normaliser | .442 | **.318** | - | measured |
| Surface roughness | .03 | .03 near, .12 far | - | |
| Coral specular / roughness | default | .15 / .6 | - | index-matched |
| Exposure bias | x1.6 in shader | +0.7 | EV | same value |
| Bloom | 0 | 0.4 | - | GUESS |
| Vignette / fringe / grain | 0 | .3 / .3 / .1 | - | GUESS; grain costs bitrate, drop first |
| DOF | f/32 | f/8, focus 2.5 m | - | GUESS |

If sun colour becomes near white, the surface materials' K term supplies the tint, and the fog's albedo supplies the water's colour. Change both together.

---

## 11. Corrections to the plan and to our files

1. Assert SM6 at start-up; re-shoot everything.
2. `aq_scene.py`: `sky_scatter` has no effect with Lumen on.
3. `aq_scene.py`: `far_colour` must match L_inf, or be replaced by the matched height fog; the reflected reef uses it.
4. `common.hlsl`: `ray_mask` constant 0.318; carry 1/6. `soft` has no effect in fog.
5. `water.hlsl`: remove. Absorption moves into the materials, tone mapping goes back to the engine.
6. `DefaultEngine.ini`: move the fog grid lines out of RendererSettings.
7. "4K60 from 1440p internal on the laptop" should read "1080p internal, and probably 1440p-1800p output".
8. Colours from Python: named arguments only.

Order of work: SM6 re-render, fog calibration (three stills), absorption into materials, engine tonemapper, reflection settings, shafts, atlas, snow.

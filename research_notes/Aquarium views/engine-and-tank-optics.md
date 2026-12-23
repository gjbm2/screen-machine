# Shared engine work and tank optics: research note, 23 Dec 2026

1. **Flat-glass refraction is one number.** Put the drawing eye 1.36 times further from the glass than the real eye. In a tank 0.6 m deep, seen from 2.5 to 3 m, everything lands within 2 to 3.5 pixels of the truth on a 4K screen. It costs nothing to draw.
2. **It is right for one eye only.** At 1 m the same setting is about 92 px out at the edge, and nobody gets parallax. That is the wall screen's limit, not the engine's.
3. **From a sofa, a tank's side panes are perfect mirrors, each about 6 to 7% of the picture.** They only show what lies within 11 to 13 cm of the glass, so build a mirrored copy of that strip. No reflection pass.
4. **A TV hung 2 m up can't show a tank honestly.** From a sofa you would look up past the gravel. Draw the eye at mid-pane.
5. **Lamps: place each engine light at 1.33 times its height above the water** and the falloff is right. Draw shimmer in our own materials; the engine's light-pattern atlas is too coarse.
6. **A second exhibit needs three things first:** the exhibit argument obeyed, scale and eye per exhibit, and sun and water as live values. Today moving the sun leaves the shimmer, haze and coral light behind.
7. **One wire change covers jellies, trailing fins and long arms:** let each species add a tail of 16-bit numbers to its 32-byte record. No planned animal needs a skeleton.
8. **Leave off:** Substrate, MegaLights, Nanite foliage, cloth, Niagara, planar reflections, and order-independent transparency (fallback only).
9. **10-bit video on the link alone buys almost nothing.** In a CPU test, 10-bit to the TV with ordinary fine dither was *worse* near black, because the browser rounds to 8 bits. It helps only with a 16-bit frame inside stream_service and dither sized for 8 bits.
10. **Two screens from one RTX 4060:** about 16 ms a frame for 60 fps at 1440p, scaled from laptop figures, with nothing to spare. Finsbury's screens are set to 30 fps today, which fits. Nobody has measured it.

**Marks.** **V** = VERIFIED: source, code, picture or API reply opened, or computed or measured here. **R** = REPORTED, second hand. **G** = GUESS, or a design choice of mine. "Computed" is V only as far as its stated inputs go. Engine paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/`; `Renderer/` means `Source/Runtime/Renderer/Private/`. Unreal was not run for this note.

---

# Part A. Tank optics for flat glass

## A1. The refracted view

**Method.** `aquarium/service/views.py` already hands the engine an eye and the corners of the pane, and `FSMGlass::Set` (`SMView.cpp`) builds a slanted view with its near plane on the glass (V). For a tank, move that eye straight back from the glass by a factor k, keep its sideways position, and change nothing else. Water distances still start at the glass, so haze stays right (V, code).

Textbook k is water's index, 1.333. That is exact only straight ahead. A slightly larger k spreads the error (V, computed against Snell's law; 1.66 x 0.93 m pane, 4K pixels of 0.43 mm):

| Real eye | Tank to 0.6 m: k = 1.333 | Best k, worst error | Open water to 20 m: best k, worst error |
|---|---|---|---|
| 3.0 m | 6.1 px | 1.355, **1.5 px** | 1.355, 9.8 px |
| 2.75 m | 7.8 px | 1.359, **1.9 px** | 1.359, 11.8 px |
| 2.5 m | 10.1 px | 1.364, **2.5 px** | 1.364, 14.4 px |
| 1.5 m | 39.5 px | 1.416, 9.7 px | 1.416, 40 px |
| 1.0 m | 104.8 px | 1.511, 25.5 px | 1.511, 83 px |

**Use k = 1.36.** Worst error in a tank: 3.5 px from 2.5 m, 2.1 px from 2.75 and 3 m, 29.5 px from 1.5 m and 92 px from 1 m (V, computed). With no refraction at all, a point 0.5 m deep is 78 px out at the screen's edge (V, computed).

**Limits**
- **One fixed eye.** If you step 1 m sideways at 2.75 m, something 0.5 m deep should slide 12 cm across the glass (V, computed). It will not. No projection fixes that. Slow movement, haze and things crossing in front of each other must carry the depth.
- **Straight edges** at the back should bow by 1.0 px at 0.5 m deep and 3 px at 2 m (V, computed). Skip it.
- **Colour fringing** should be 1.6 px red to blue at the edge at 0.5 m, and 4.7 px at 2 m (V, computed). Skip it: chroma travels at half resolution. The glass itself shifts things 0.3 mm. Ignore it.
- **An exact version** would shift every vertex by its own error. It also moves shadows and lighting. Not worth 2 px.

**Life size is a separate choice.** At a drawn eye of 1.36 x 2.75 m the picture covers 25 degrees across. The reef's covers 58 (V: `EYE_BACK = 2.9/3.2`). So the reef is a deliberate wide-angle view, and k means nothing there. Tanks must use scale 1.0 and the real eye, or a 3 cm tetra will not read as 3 cm. At life size that tetra covers 69 px at 4K, or 46 px at 2560x1440, at the glass; 61 px half a metre in (V, computed).

**Fix the picture width first.** Finsbury's room file records each picture as 2.0 m wide, and `views.py` believes it (V). A 75 inch panel is 1.66 m, which every sum here uses. Also, the 0.5 eye blend moves the eye back as well as sideways: finsbury's pair gets 2.40 m and a 40 degree field today, not 58 (V, `windows()` run by the checker). A tank must set its eye distance after any blend.

**Eye height, which nobody has raised.** The room file puts the TV centres 2.03 and 2.11 m up (V, `deployments/finsbury/lights/space.added.yaml`; the accuracy is doubtful). A seated eye is about 1.2 m up (G). For a tank 0.55 m deep hung there (V, computed):

| Drawn eye height | Underside of the water surface | Top of the sand |
|---|---|---|
| Honest, 1.2 m | 16.5 cm of the 93 cm picture | **hidden: you look up past it** |
| 1.7 m | 10.4 cm | 0.6 cm |
| Mid-pane, about 2.07 m | 5.7 cm | 5.4 cm |

Use mid-pane. It matches how every tank photograph is taken, and no viewer can check it because nothing moves with the head. **Test:** two stills on a TV at its real height, one honest and one mid-pane.

**First spike:** a grey box, 1.66 x 0.93 x 0.55 m, with a 10 cm grid on every wall. Compare one frame with the Snell calculation at 20 grid crossings. Pass: all within 4 px. It fails if the error is over 10 px, which would mean the pane size or eye is wrong, not the method.

## A2. Mirrors in the side panes and the surface

**What must be there.** Water to air reflects totally beyond 48.6 degrees. For a front window that means a side pane is a full mirror for any viewer within 61.8 degrees of straight on, which is everyone (V, computed). A real planted tank shows it plainly: both ends repeat the plants, and the top band is a rippled, upside-down copy (V, looked at: [Wikimedia Commons, "Aquascaping Naturaquarium mit Javafarnen"](https://commons.wikimedia.org/wiki/File:Aquascaping_Naturaquarium_mit_Javafarnen.webp), CC BY-SA 4.0). Without it a tank looks like a box cut out of a bigger scene.

**How much of the picture** (V, computed; 0.5 to 0.6 m deep)

| Eye | Each side pane | How far the mirror sees from the pane |
|---|---|---|
| 2.75 m | 5.9 to 6.9% of the width | 11 cm at 0.5 m deep, 13 cm at 0.6 |
| 1.5 m | 9.7% | 20 cm |
| 1.0 m | 12.9% | 27 cm |

The last column is the useful one. **The mirrored world is a strip, not a tank.** A 25 cm strip covers every case but the last.

**Three ways to draw it**

| | How | Cost | Verdict |
|---|---|---|---|
| **Mirrored strip** | Copy every object within 25 cm of the pane to the far side. Leave the pane itself undrawn | About 6% more picture at each end, drawn once at full sharpness. Under 0.5 ms (G) | **Use this for side panes** |
| **Second view through the pane** | Reflect the eye in the pane's plane and draw an ordinary view whose glass is the pane. `FSMGlass::Set` takes any upright rectangle, and near plane = pane, so nothing needs clipping (V, code) | A whole extra view for every mirror on every screen: 1 to 3 ms each (G). It must output unprocessed light; ours outputs the finished picture, `SCS_FinalColorLDR` (V) | Fallback |
| **Engine planar reflection** | `UPlanarReflectionComponent` | Needs `r.AllowGlobalClipPlane`: about 15% on every base-pass triangle, always (V, its own help text). Redrawn for every screen (V, `Renderer/SceneRendering.cpp`) | No |

**The light comes free.** Real light meets the pane the same way: anything entering the water within about 62 degrees of vertical reflects off the sides totally (V, computed). So put a mirrored copy of each lamp beyond the pane, let real and mirrored lamps light both sides, and the tank gets the true brightening along its ends. The pane must not cast a shadow.

**Details for the mirrored strip**
- Fixed objects: a mirrored transform. Unreal tracks the sign of each instance (V, `DeterminantSign` in `Shaders/SceneData.ush`). Use a separate component for the copies.
- Fish: left and right match, so no mirrored mesh is needed. Reflect position and heading, flip the sign of the bend, and move the tail beat half a cycle. Fish are normally 0 to 5 in the strip.
- Our own materials work from world position. In the copy they must fold it back first, `x -> 2 w - x`, or the shimmer will not match at the join.
- Fold with the *previous* position too, or the upscaler will smear the copy.

**The water surface.** From mid-pane the band is 5.7 cm, about 6% of the height, and mirrors only the top 6 to 7 cm of the tank at 0.55 m deep (V, computed). Mirrored lamps are wrong here: they would light the tank from below. In order:
1. Give the surface our own material, which steps along the reflected ray through the picture already drawn. Translucent surface materials may read scene colour (V, `Source/Runtime/Engine/Private/Materials/HLSLMaterialTranslator.cpp:8451`). Bend the ray by the ripple slope. Under 0.5 ms (G). It misses anything outside the frame; use the average colour of the back wall there.
2. If that shows holes, use a second view through the surface at 960 x 128, every other frame. Ripples hide its softness and delay.

**Snell's window can't be seen** through the front of a home tank or from the reef's eye. It would need a ray 41 degrees above level in the water. The top of the pane gives 7 degrees from mid-pane, and 19 from an honest sofa eye (V, computed). Don't build one.

**Open water and reef:** keep the painted mirror in `surface.hlsl`. The far surface is hazed and moving, so nobody can check it.

**First spike:** the grid box again, with three coloured blocks 5, 15 and 30 cm from the pane, one fish crossing, and both routes drawn. Record GPU time and look at the corner join. **Kill result for the strip:** a visible seam where shadow, haze or shimmer changes at the pane. Volumetric fog does not read lighting channels (V: no reference in `Renderer/VolumetricFog.cpp`), so lights can't be separated by channel inside fog. Tanks should not use fog anyway.

## A3. Lamps, shimmer and falloff

**Falloff.** The same moved-point trick works for a lamp. For one hanging H above the water, place Unreal's light at 1.333 H and multiply its strength by 1.78 (1.333 squared). Unreal's inverse-square law then gives the true brightness down the axis (V, computed):

| Lamp above water | 10 cm deep | 20 cm | 30 cm | 45 cm | 60 cm |
|---|---|---|---|---|---|
| 15 cm | 0.44 | 0.25 | 0.16 | 0.09 | 0.06 |
| 25 cm | 0.59 | 0.39 | 0.28 | 0.18 | 0.13 |
| 40 cm | 0.71 | 0.53 | 0.41 | 0.29 | 0.22 |

This is most of what makes a tank look lit by a lamp and not by the sun. Coral keepers aim for about 75 to 150 PAR low down for soft and large-polyp corals and 200 to 350 high up for branching ones (R, Bulk Reef Supply, search summary), which is the same 2 to 3 times drop. Water itself absorbs almost nothing over half a metre: let the lamp do the falloff, and use thin haze only for dark Amazon water.

**Shimmer depends on the size of the lamp.** Blur of the bright lines (V, computed: source size / height x depth / 1.333):

| Lamp | 15 cm deep | 30 cm | 50 cm | Shimmer |
|---|---|---|---|---|
| Halide arc, 15 mm at 30 cm | 6 mm | 11 | 19 | sharp lines |
| LED spot, 30 mm at 25 cm | 14 mm | 27 | 45 | clear lines high up, soft at the sand |
| LED cluster, 45 mm at 25 cm | 20 mm | 41 | 68 | soft |
| T5 tube, along its length | 675 mm | 1350 | 2251 | none that way |
| LED panel, 30 cm | 135 mm | 270 | 450 | none |

A reef supplier says the same: "very pronounced shimmer" from a compact LED, muted by diffusers and T5 tubes (V, [Bulk Reef Supply on the Kessil A500X](https://www.bulkreefsupply.com/content/post/brstv-investigates-kessil-a500x-led-light)).

- **Home reef:** two or three LED spots, clear shimmer. It sells the evening picture.
- **Green planted tank:** a panel. Even light, little shimmer.
- **Amazon and goldfish:** one spot, off centre, soft lines and a dark far end.

**Ripples.** Waves of 2 to 20 cm run at 11.6 to 2.8 Hz. To focus at 45 cm deep they need to be only 0.09 mm (2 cm waves) to 9 mm (20 cm waves) high (V, computed). Keep most energy at 5 to 12 cm, which is 4 to 6 Hz. At 30 fps a 2 cm wave gets under three frames a cycle and will flicker: leave waves under 4 cm out there.

**In the engine**
- Compute shimmer in our own materials, as the reef does with `caustic()` in `aq.hlsl`. Replace the sun's direction with the ray from the lamp's raised position, and widen the wave filter with the blur above.
- **Don't use the light-pattern atlas for lines.** Each light gets 128 x 128 pixels (V, `r.LightFunctionAtlas.SlotResolution`, `Renderer/LightFunctionAtlas.cpp`): 13 mm each across a 1.66 m tank. The older full-resolution path outputs grey only (V, `Shaders/LightFunctionPixelShader.usf`).
- Shadows: normal virtual shadow maps, one or two lamps casting. Mirrored lamps outside the tank cast only for the strip.
- Leave Lumen's bounce on; a tank is a small box full of bounce. Reflections stay off.

**First spike:** a sand floor, one white rock and one lamp at 25 cm. Compare with tank footage under a single LED. **Kill result:** lines that look like a scrolling texture. That usually means the net keeps its shape; it should form and break within about a quarter of a second.

## A4. Bubbles, flow, fine particles

Draw all three as the reef's snow is drawn: one mesh of small cards moved in the vertex shader (`snow_move.hlsl`). It is deterministic, has exact motion vectors and is almost free. Niagara adds nothing here.

**Bubbles**

| Across | Rise in clean water (V, computed, Mendelson) | On screen at life size, 4K |
|---|---|---|
| 1.5 mm | 0.33 m/s | 3.5 px |
| 2 mm | 0.30 | 4.6 px |
| 3 mm | 0.26 | 6.9 px |
| 5 mm | 0.24 | 11.6 px |

- In ordinary tank water the small ones rise up to half as fast (R). Use 0.15 to 0.25 m/s.
- Under about 1 to 2 mm they go straight up; larger ones zigzag or spiral (V, abstract of Wu and Gharib, arXiv patt-sol/9804002). Path width 1 to 2 diameters at 5 to 7 Hz is a G.
- At 0.25 m/s a bubble moves 9.6 px a frame at 60 fps and 19 px at 30. Draw each as a short streak, half a frame's travel long, or it reads as a string of dots.
- Shade with a bright rim and a dark centre. A bubble under water reflects totally near its edge.
- **Restraint:** plants in strong light release a few thin strings of fine bubbles. A curtain or an air stone belongs only to the goldfish dressing, if anywhere.

**Filter flow.** One slow swirl does three jobs: it leans plants, drifts specks and pushes fish. Send 4 to 8 numbers for the tank (outlet place, direction, strength, swirl), like the surge. Sway plants by the same field, delayed along the stem.
Peak speed 5 to 15 cm/s near the outlet and 1 to 3 cm/s elsewhere (G).

**Specks.** A home tank is filtered. Use a tenth of the reef's snow or less, 0.1 to 0.5 mm, visible only in the beam (G). At the minimum of one pixel each looks 0.65 mm wide at 1440p, so lower its brightness by the area ratio or it will read as dirt.

## A5. Reflections of the room: none

The TV already reflects the real room on its real surface. A painted second room would disagree with it, and would not move as the viewer walks past. Real tank photographs look better without. The one glass cue worth having is at the edge: a thin bright line of silicone or cut glass down each side, about 6 to 10 mm (G), just inside the frame. It also hides the join between tank and mirror.

---

# Part B. What Unreal 5.9 can do for us

## B1. Status, from the installed source

| Capability | Status in 5.9 | What we would write | Cost | Decision |
|---|---|---|---|---|
| **Substrate** | Present, `r.Substrate` defaults to 0, so off here (V, `Renderer/Substrate/`, our `DefaultEngine.ini`). Production-ready since 5.7 (R) | Rebuild every material and re-tune the look | Unknown | **Leave off.** The present material models cover wet flesh and thin fins |
| **Ordinary translucency** | Instances draw in the order given (V, `bPreserveInstanceOrder`, `Source/Runtime/Engine/Private/InstancedStaticMesh.cpp:1326`) | Sort far to near in `SMSchool.cpp` as it writes the instances. Python can't do it by sending a new order: a record's place is the animal's identity (V, `TakeRoster`), so its last position, seed and size must move with it | Overdraw only | **Use** |
| **AVBOIT** (order-independent) | Built in and the default method, but **off for non-Nanite meshes**: `r.AVBOIT.NonNanite` 0 (V, `Renderer/OIT/AVBOIT.md`). Depth order kept at 1/8 resolution in 128 slices | One setting | Three full-size targets, plus 60 to 90 MB a view at 1440p (computed) | **Fallback only** |
| **TSR with vertex movement** | Works if the previous position is supplied, as `fish_move` does (V). `r.TSR.ThinGeometryDetection` exists, default 0 (V, `Renderer/PostProcess/TemporalSuperResolution.cpp`) | Previous position in every new shader | 4.51 ms to 4K on the laptop (V, `underwater-look.md`) | **Use.** Try thin geometry for plants and arms. Watch quick fish for trails: `M_Fish` uses the two-sided foliage shading model, which that setting relaxes most (V) |
| **TSR with translucency** | A material can write its own motion and depth (V, `bOutputTranslucentVelocity`, `Materials/Material.h:1120`; `r.Translucency.Velocity` 1) | Tick it on jelly bells and clear fins | Small | **Use** |
| **Light patterns for lamps** | Atlas, 128 px a light. Works for spot, point and rectangle lights, in fog and Lumen too (V) | Nothing | 1.11 ms for all lights with the reef's one (V) | Fog and bounce only. Lines in materials (A3) |
| **MegaLights** | Needs hardware ray tracing (V, `Renderer/MegaLights/`), which the project has off. Production-ready since 5.8 (R) | Turn ray tracing on everywhere | More memory, unknown time | **No.** It is for hundreds of lights. We have one to six |
| **Nanite foliage** | `r.Nanite.Foliage` still "Experimental" (V) | New asset pipeline | Unknown | **No.** Plain Nanite with masked leaves and our sway |
| **Dynamic Wind** | Experimental plugin (V, its `.uplugin`) | Skeleton for each plant | Unknown | **No.** Water sway is slower and simpler than wind |
| **Skinned meshes in Nanite** | On by default (V, `r.Nanite.AllowSkinnedMeshes` 1) | See B3 | Unknown | Later |
| **Niagara from Python** | An experimental toolset can now make and wire systems (V, `Plugins/Experimental/Toolsets/NiagaraToolsets`) | A graph by script | Unknown | **No.** Shader cards do it all |
| **Chaos Cloth** | Ships; it works on one component at a time, not on instances (V, plugin). Editor production-ready in 5.8 (R) | Skeleton, weights and cloth asset for each animal | High per animal (G) | **No** |
| **Path tracer** | Present; needs hardware ray tracing (V, `Renderer/PathTracing.cpp`) | A separate copy of the project with ray tracing on | Offline only | **Once per tank view,** to check bounce and falloff. It will not produce our wave shimmer; that is material code |
| **10-bit HEVC** | Our render target is already 10-bit (V, `PF_A2B10G10R10`). Our encoder is 8-bit (V, `SMEncoder.cpp`). The 4060's encoder supports 10-bit HEVC, and the P4000's too (R, [Wikipedia, NVENC](https://en.wikipedia.org/wiki/Nvidia_NVENC)) | P010 textures, Main10 profile, both ends | About 1 day's care for a small gain (G) | **After the TV test** (Part D) |

## B2. Trailing parts: four ways

| Way | Good for | Verdict |
|---|---|---|
| **Shader alone**: a delayed copy of the body wave | Discus and angelfish threads, short tails, tentacle flutter | **Use.** It can't settle after a turn |
| **Lagged numbers from Python**, 4 to 16 for each animal | Goldfish tails, ray tails, simple jelly arms | **Use.** The main tool |
| **Full strands from Python**, hundreds of points in a texture | Sea nettle arms, 352 points an animal (`jellies.md`) | **Use for nettles only** |
| **Engine splines or cloth** | One hero object | **No** |

**A chain that can't blow up** (G as a choice; the towed-chain curve itself is standard). Each point keeps its distance from the one before and otherwise stays where the water leaves it:

`p_i <- p_i + u_water dt`, then `p_i <- p_(i-1) + L (p_i - p_(i-1)) / |p_i - p_(i-1)|`

- Root `p_0` is the fin or bell edge. There is no stiffness to tune, and it is stable at any step.
- Add a pull towards the rest shape for fins: `p_i += (rest_i - p_i)(1 - exp(-dt / T))`, with T from 0.15 s (discus) to 0.6 s (veil-tail goldfish) (G; fit to footage).
- Send the bend between segments, not positions, so the numbers stay small and the length can't change.

## B3. Skeletons for many animals

5.9 has the piece we would need. `UInstancedSkinnedMeshComponent` draws many skinned animals together, and `UAnimRuntimeTransformProviderData` lets C++ hand over each animal's bones, now and previous, every frame (V, `Source/Runtime/Engine/Classes/Animation/AnimRuntimeTransformProviderData.h`; the renderer uploads both, `Renderer/Skinning/AnimRuntimeTransformProvider.cpp`). In the folders searched, the only other user was the experimental UAF plugin (V), so it is little trodden.

**Nothing on the build list or among the candidates needs it.** Fish, sharks, rays, jellies and garden eels are all a body curve plus trailing parts. The one hero that might is a manta, if its shader wing fails (`open-water.md`), and for one or two animals the ordinary `PoseableMeshComponent` is simpler. Turtles would need bones. So would seals, octopus and shrimps, which are already ruled out.

## B4. Capability by view

**N** = needed. **w** = would improve it. **-** = not needed. The reef column includes dusk and moonlight.

| Shared work | Reef | Jellies | Open water | Fresh-water | Kelp | Home reef | Sand flat | Gold-fish | Deep sea |
|---|---|---|---|---|---|---|---|---|---|
| 1 Exhibit switch, own folder and settings | - | N | N | N | N | N | N | N* | N |
| 2 Sun and water as live values | **N** (dusk) | N | N | N | N | w | N | N | N |
| 3 Life size, real eye | - | N | N | N | w | N | w | N | w |
| 4 Refracted eye (k) | - | N | w | N | - | N | - | N | - |
| 5 Side and surface mirrors | - | - | - | N | - | N | - | N | - |
| 6 Lamps with falloff | - | N | w | N | - | N | - | N | - |
| 7 Lamp shimmer | - | - | - | w | - | N | - | N | - |
| 8 Record tail, lagged parts | - | N | w | w | - | w | N (eels) | **N** | N |
| 9 Full strands in a texture | - | **N** | - | - | - | - | - | - | w |
| 10 Sorted translucent bodies | - | w | - | w | - | - | - | w | **N** |
| 11 Current-driven sway | have | - | - | N | **N** | N | w | w | - |
| 12 Thin things stay steady (TSR) | w | **N** | - | N | N | N | N | w | N |
| 13 Fog shafts | have | - | N | - | **N** | - | w | - | - |
| 14 Glow colours | - | - | - | - | - | **N** | - | - | N |
| 15 Bubbles, filter flow | - | - | - | w | - | w | - | w | - |
| 16 Dark, smooth video path | **N** (moon) | N | N | w | w | w | - | - | **N** |
| 17 Skinned instances | - | - | w | - | - | - | - | - | - |
| 18 Path-traced reference | - | - | - | w | - | w | - | w | - |

\* As a dressing of the freshwater exhibit it needs the settings, not a new map.

**What the table says**
- Rows 1, 2, 3, 12 and 16 serve nearly everything.
- Rows 4 to 7 are one package, "the tank". Freshwater, home reef and goldfish share it, and nothing else does.
- Row 8 is cheap and opens four views. Row 9 is for nettles.
- Kelp needs almost no new engine work beyond rows 1, 2 and sway. Its risk is the plants themselves.

## B5. Build order of shared work

| # | Work | Unlocks | Size |
|---|---|---|---|
| 1 | **The dark-gradient test on a real TV** (D2) | Decides jellies' background, moonlight, deep sea | Small. No engine work |
| 2 | **Sun and water as live values** | Reef dusk now; every later view | Medium. Do it with the reef's day |
| 3 | **Exhibit switch, scale and eye per exhibit** | Any second view | Medium |
| 4 | **Two views on the 4060, measured** | Sets every view's budget | Small, once on PC22 |
| 5 | **Record tail** | Jellies, eels, goldfish, rays | Small |
| 6 | **Strand texture** | Nettles | Medium |
| 7 | **Dark video fixes** the test asks for | Moonlight, jellies | Small to medium |
| 8 | **The tank package**: k, mirrors, lamps, shimmer, flow | Freshwater, home reef, goldfish | Large |
| 9 | Current sway for tall plants | Kelp, planted tank | Medium |
| 10 | Glow colours | Home reef | Small |

Items 5 and 6 come before 8 because jellies are next on the list. If freshwater goes first, swap them.

---

# Part C. What must change for a second exhibit

## C1. What is reef-only today (V, read in code on 23 Dec; these files are changing)

| Where | What |
|---|---|
| `aquarium/service/config.py` | `EXHIBITS = {"reef": "/Game/Aquarium/Reef"}`. `missing()` and `command()` take an exhibit, but default to reef |
| `aquarium/service/__main__.py` | Checks the `exhibit` query, then ignores it. Hub keyed by screen alone. Reads `reef.yaml` by name. Its one parameter, `daylight`, moves only exposure |
| `aquarium/service/views.py` | `SCALE = 1.6`, `EYE_BACK`, `EYE_DROP`: one value for everything |
| `aquarium/service/world/` | `sim.py`: one cast, one brain, one event programme with reef events. `terrain.SURFACE_Y`, `window.HAZE_M = 23`, `animals.GLASS_M`, `water.py` swell |
| `aquarium/unreal/Python/aq_materials.py` | `LOOK` values pasted into shader text as `@TOKENS@`. Assets have fixed names in one folder, so a second exhibit would **overwrite the reef's** |
| `aquarium/unreal/Python/aq_level.py` | `LEVEL = ROOT + "/Reef"`, one sun, no lamps |
| `stream_service/plugins/sources/aquarium.py` | `enum(["reef"])` |
| `stream_service/plugins/_lib/aquarium_feed.py` | Sends the exhibit correctly. But a poster needs mean luma of 24 and spread of 6 (V). On the empty test gradients of D2, near black fails both (22, 3.0) and moonlight just misses on spread (28, 5.5), so deep sea would **never save one** and moonlight might not. Jellies on lit blue pass (51, 10.6) |

## C2. One file per exhibit

`aquarium/scene/<exhibit>/exhibit.yaml`, read by both the service and the build scripts:

```yaml
map: /Game/Aquarium/Freshwater
world: aquarium.service.world.tank:Tank     # reef keeps today's World
scale: 1.0
eye: {mode: life, distance_m: 2.75, height: mid-pane, refraction: 1.36}   # reef: {mode: wide, back: 0.906, drop: 0.094}
look: {...}          # sun, water, haze: starting values only
params: {...}        # what daylight and mood move
poster: {min_luma: 4, min_std: 1}
```

- **Restart the engine when the exhibit changes.** Its links live in a world subsystem and the map is on its command line (V), so changing map in place would drop them anyway. The poster covers the gap. A restart also returns all memory, which matters on 8 GB.
- **One rule is needed.** After a cut, the old feed lingers 20 s (V, `GRACE`), so the service can be asked for two exhibits at once. The newest request wins; a screen asking for another keeps its poster.
- **Two screens on two different exhibits** would need two engines. Not on one 8 GB card. Two tanks side by side are one exhibit with two boxes.
- Give each exhibit its own content folder and material names, and share the shader files.

## C3. Sun and water as live values

`sun.dir` today turns the engine's light only (V, `SMParams.cpp`). `@SUN@` is baked into `aq.hlsl`, and five other shader files use the sun through it. So at dusk the shadows would swing while shimmer, haze brightening and coral light stayed at noon. **This breaks the reef's own day, not just the second view.**

| Value | Shader files that bake it | Move to |
|---|---|---|
| `SUN` | `aq.hlsl` (others through it) | One vector, set by the same command as the light |
| `SURFACE_M` | `aq`, `reef_end`, `snow_light`, `sun_light`, `surface`, `water_volume` | One number, fixed per exhibit |
| `SIGMA`, `SIGMA_FOG` | `aq`, `surface`, `water_volume` | Two vectors |
| `VEIL_TOP`, `VEIL_MID`, `VEIL_LOW` | `aq` | Three vectors. These carry dusk and moonlight |
| `SHAFT_ALBEDO`, `LF_GAIN`, `SKY`, `REEF_LIGHT`, `SNOW_LIGHT` | one file each | Vector and numbers |
| `WAVES` (20 waves) | `aq` | **Leave baked,** per exhibit. It is a loop the compiler can unroll, and wave shape need not change live |

`MPC_Aquarium` already carries the surge and clock, and `mpc.*` is already settable, so no new plumbing is needed: only the shaders and `aq_materials.py` change. The cost is a few constant reads, too small to notice (G).
**Check:** with the live values set to today's numbers, one frame must match the current reef within a code or two. Then swing the sun by 40 degrees and confirm shimmer, shadows and shafts agree.

## C4. The animal record

**Today** (V, `protocol.py`, `SMProtocol.h`, `SMSchool.cpp`): 32 bytes for position, rotation, tail phase, pectoral phase, two strengths, bend, flags, speed and 16 spare bits. The engine turns that into 12 numbers for each instance: six values, now and previous (counting seed and variant). Speed is sent but not used by the pose.

**The opening is already there.** Each group's header carries its record length on the wire, but both ends reject anything but 32: `protocol.py:114` and `SMStateLink.cpp:108` (V).

**Proposal: a tail.** Record length becomes `32 + 2n`, where n is fixed for each species and declared in the `species` command. The tail is n signed 16-bit numbers whose meaning belongs to that species' shader.

| Animal | n | Meaning | Numbers per instance |
|---|---|---|---|
| Reef fish, sharks | 0 | as now | 12 |
| Jelly bell | 4 | bell squeeze, edge lag, tilt lag x and y. Phase and strength stay in the main record | 20 |
| Goldfish, discus, manta | 4 to 8 | tail lag sideways and up, roll lag, spread; or left wing, right wing, held angle | 20 to 28 |
| Garden eel | 8 | bend at 8 points up the body; height out of the sand uses the spare field | 28 |
| Long simple arms, comb jelly tentacles | 16 | 8 joints x 2 bends | 44 |
| Sea nettle arms | about 1056 | 352 points x 3, relative to the bell | goes to a texture |
| Skinned animal, if ever | bones x 7 | rotation and offset | goes to the bone provider |

- **n up to 16:** the numbers go to per-instance data, now and previous. The engine computes storage from the count (V, `CalcPayloadDataStride`, `InstanceDataSceneProxy.cpp:117`). **The cap is 255 numbers per instance** (V, `INSTANCE_CUSTOM_DATA_COUNT_NUM_BITS`, `Shaders/Shared/SceneDefinitions.h:19`), so 44 fits. It has not been run.
- **n over 16:** the plug-in writes the tail to a float texture, one row for each animal, now and previous. `jellies.md` proposes a separate strands message. The tail does the same job with one packet type, one interpolation path and one hidden/jump rule. Its 2.1 KB at 60 Hz for 20 animals is 2.5 MB/s, no problem on a local link.
- **Files:** `aquarium/service/protocol.py`, `aquarium/service/world/animals.py`, `SMProtocol.h`, `SMStateLink.cpp`, `SMSchool.cpp`, `SMSubsystem.cpp` (the `species` command), `aq_materials.py`, and one shader per new body type.
- **Interpolate** the tail as plain numbers. Wrap nothing: angles are bends within +/- pi. Reset the previous values on the jump flag, or a wrapped jelly will streak.
- **Raise the movement limit** for each species: `aq_materials.py` caps vertex movement at 60 cm (V). Long arms and a manta exceed it, and would be cut off at the picture's edge.

**Known-answer test before any animal:** a rod with 8 joints. Send a sine down it and compare the drawn tip with the Python tip. Pass: under 1 px, with no smear in a still taken mid-swing.

---

# Part D. Two screens, 8 GB, and the video path

## D1. One RTX 4060 drawing both

**Why one card: this is a choice, not a limit found in the engine.** Unreal 5.9's hardware file calls Pascal, the P4000's generation, "Out of support" and names 582.28 as its last driver. Older drivers are on a deny list (V, `Config/BaseHardware.ini`). By default that only shows a pop-up; it does not refuse to run (V, `r.WarnOfBadDrivers`, `r.BadDriverWarningIsFatal` 0, `DynamicRHI.cpp:40`). With driver 582.28, which is also new enough for the 4060, both cards pass. Whether the P4000 is fast enough for one view at 30 fps, and whether two engines are bearable, is unproven. A dismissable pop-up still matters on an unattended machine. Turing and later need 552.44 or newer. The 4060's driver was noted as 566.14 (V, `docs/DISPLAY_CONTROL_LAYER_DESIGN_2026-10.md`; not rechecked), so it passes the block but is below the suggested 591.86.

**The only measured frame** is the laptop's: 28.7 ms, 1080p drawn, 4K out, every feature on, about 500 instances (V, `underwater-look.md`). Reflections, now off, were 8.97 ms of it. Scaling the rest to 1280x720 drawn and 1440p out (**G**, by pixel count):

| | One view | Two views |
|---|---|---|
| Shadow depths, mostly shared | 2.7 ms | 3.0 |
| Upscaling to 1440p | 2.0 | 4.0 |
| Fog, coarser grid | 0.6 | 1.2 |
| Lighting, shadow projection, lights | 1.9 | 3.8 |
| Base, post, other | 1.9 | 3.8 |
| **Total** | **about 9 ms** | **about 16 ms** |

- **The base run is weak evidence.** Its own note calls it about 20 s long, not thermally settled, and says the bounce-light pass read 0.21 ms, "too low", so work may be hidden (V, `underwater-look.md`). Read 16 ms as a floor.
- 60 fps allows 16.7 ms, before encoding, the desktop, stream_service and a finished reef's extra coral. The 4060 is a desktop card with a higher power limit than the 60 W laptop chip, so it may be faster. **Not measured.**
- **Finsbury's screens are set to 4K at 30 fps** (V, `hevc-2160p30` in `publish-destinations.json`). Drawing 60 to show 30 wastes half the card. Either draw 30, which fits, or move the screens to 60 first.
- 30 fps is weaker for this: a fish crossing at half the screen a second jumps 64 px a frame. Slow views (jellies, kelp, tanks) suffer least, darting reef fish most.
- Both views are drawn from one scene in one submission (V, `SMViewportClient`, `BeginRenderingViewFamilies`). Every per-pixel pass is paid twice.

**Give up quality in this order:** fog grid, second lamp's shadows, internal resolution to 45%, bounce quality, then 30 fps. Never drop the upscaler's history or the previous positions: that turns fine detail into crawl.

**Memory on 8 GB** (the first row is measured, the rest G)

| | GB |
|---|---|
| Unreal, one view, small reef | 3.6 (V, laptop) |
| Second view's buffers and history | 0.3 to 0.6 |
| Finished exhibit's extra textures and meshes; streaming pool capped at 2 GB (V) | 0.5 to 1.0 |
| stream_service, decode and encode, two screens | 0.4 to 0.8 |
| Windows desktop and browser | 0.5 to 1.0 |
| **Total** | **5.3 to 7.0** |

It fits only while one exhibit is loaded and nothing else heavy (image generation, karaoke separation) uses that card. When memory runs out Windows pages, which looks like stutter and not an error.

**First spike (PC22, reef as built):** two views at 1440p out for 20 minutes with stream_service running. Record GPU time, memory and late frames. **Pass:** 14 ms or less at the 95th percentile and 7 GB or less. **If it fails** at 720p drawn with the coarse fog grid, plan 30 fps for finsbury and stop designing for 60.

## D2. Dark and smooth pictures, end to end

**The path today** (V, code)

| Step | Bits | What happens |
|---|---|---|
| 1 Unreal finishes the frame | 10 | `PF_A2B10G10R10` |
| 2 `SMRgbToNv12.usf` | **8** | Moving noise of half a code |
| 3 Our HEVC, 120 Mbit/s | 8 | Fast preset, adaptive quantiser off |
| 4 `aquarium.py` composites | **8** | Scales up, sharpens 0.6, fixed 8x8 dither, into an 8-bit RGBA frame |
| 5 `gpu.py`, `rgba_to_nv12` | **8** | Debands **brightness only**, fixed dither. Colour is dithered but not debanded |
| 6 HEVC to the TV, 30 to 40 Mbit/s | 8 | Adaptive quantiser on |
| 7 Browser on the mini PC | **8** | Decodes; HDMI is 8-bit RGB at 4K60 (R, an inference in `docs/FRAME_PRO_SETTINGS_2026-10.md`) |
| 8 TV | ? | Local dimming, can't be turned off |

**Two things about step 5.** It smooths any area where neighbouring steps are small, so the moving noise from step 2 is mostly spent there. And blue adds only 7% to brightness, so blue steps in a jelly or moonlit background pass straight through its deband.

**CPU test, run here.** Still gradients at 1280x720 through steps 2 to 7, x265 at bit rates scaled by area. It includes stand-ins for the deband and both fixed dithers, and it rounds to 8 bits at the end as a browser would. The figure is unwanted light and dark structure at band size, as a share of local brightness: typical / worst 0.1%.

| Chain | Moonlit blue | Near black | Jelly blue |
|---|---|---|---|
| No dither anywhere (no codec) | 2.8 / 9.6% | 10.4 / 33% | 0.58 / 2.7% |
| **Today** | **1.2 / 4.1%** | **2.0 / 10.5%** | **0.40 / 1.2%** |
| Today without deband | 1.2 / 5.5% | 3.0 / 15.0% | 0.39 / 1.4% |
| Today, moving noise at step 5 | 1.3 / 5.1% | 2.5 / 11.4% | 0.43 / 1.4% |
| 10-bit link only | 1.1 / 3.9% | 1.7 / 8.7% | 0.39 / 1.2% |
| 10-bit link, 16-bit frame, 8-bit to the TV | 1.1 / 3.7% | 1.7 / 8.9% | 0.39 / 1.2% |
| 10-bit all the way, 10-bit-sized dither | 1.7 / 7.9% | **5.6 / 20%** | 0.28 / 1.0% |
| **8-bit link, 16-bit frame, 10-bit to the TV, 8-bit-sized dither** | 0.72 / 2.8% | 1.6 / 6.9% | 0.23 / 0.87% |
| **10-bit all the way, 8-bit-sized dither** | **0.60 / 2.5%** | **1.2 / 5.9%** | **0.19 / 0.76%** |
| Ideal: one dither, no codec | 0.07 / 0.30% | 0.33 / 1.4% | 0.02 / 0.07% |

**What it says**
- Today's dithers already do most of the work. The path is not naive.
- The last two 8-bit steps set the limit. A better link cannot get past them.
- **10-bit to the TV can make near-black worse.** Its fine dither is a quarter of an 8-bit step, too small to survive the browser's rounding. Keep the dither sized for 8 bits.
- Done fully, 10-bit cuts the typical fault by 40 to 50%. It does not remove it.
- `open-water.md` tested moving noise at the last step and suggests it if bands show. With the deband in the chain it did not help here. Leave the fixed pattern unless the TV says otherwise. The table judges single frames. Averaged over 8 frames, nearer to what an eye sees, moving noise draws level on jelly blue today, and is slightly better near black on the 16-bit, 10-bit route (1.19 against 1.27%) (V, the author's own output files). So don't rule it out if the path is rebuilt.
- **Not tested:** NVENC, a moving picture competing for bits, the 0.6 sharpening (it amplifies noise), what this browser really does with 10-bit video, and the TV. My figures rank the routes. They don't say what is visible.

**The test that settles it.** No Unreal needed. Feed the gradients into stream_service as an ordinary source, on a real Frame, in the dark and then lit.
1. Three clips of 60 s: moonlit blue, near black (0.5 to 2% of white) and jelly blue, each drifting slowly with a few soft pale shapes crossing.
2. Each in three versions: (a) the exact 8-bit input today's path would get; (b) the same through a 16-bit frame and Main10 with 8-bit-sized dither; (c) a PNG shown directly by the browser, dithered once. **(c) is the best the TV and HDMI can do.**
3. Look from 2.75 m and 1 m. Film the screen with a locked, manual-exposure phone to catch local dimming pumping.

| Result | Then |
|---|---|
| (a) is clean | Do nothing more |
| (a) bands, (b) is clean | Build the 16-bit frame and Main10. Check first that the mini PC's browser plays Main10; its chip does (V, `docs/archive/REFACTOR_PLAN*`) |
| (b) bands, (c) is clean | The codec is the limit: more bits for dark areas, or texture in the picture |
| **(c) bands or pumps** | **The TV is the limit. No engine work can fix it.** Drop deep sea, keep jellies on lit blue, and set moonlight's darkest tone above the level that pumps |

**What Main10 to the TV would touch:** `stream_service/gpu.py` (16-bit frame, P010 output), every compositor pass between, `encode/nvenc.py` (today "NV12" only), `encode/bitstream.py` (codec string) and `src/pages/DisplayPage/control/caps.ts` (`hvc1.2...`). The installed PyNvVideoCodec contains P010 and Main10 support (V, strings in the library). A 16-bit frame doubles compositor memory, on both screens, for every source. **It is a stream_service project, not an aquarium one.**

**Cheap help first:** keep dark views above about 2% of white, let water texture, specks and slow drift break the gradient, and exempt them from the poster limits in C1.

---

# Risks, ranked

1. **Two views at 60 fps on the 4060.** No measurement exists, and my table scales one short laptop run that may have missed work.
2. **Local dimming on dark views.** Untestable except on the TV, and nothing downstream fixes it.
3. **Mirror seam.** Shimmer, shadow and bounce must all match across the pane. Bounce from Lumen across the join is the least certain.
4. **Life size exposes assets.** At 25 degrees across, a 10 cm coral covers 231 px at 4K. These optics make a tank believable, and also make a poor model obvious.
5. **The 16 ms figure leaves out a finished scene.** Coral, plants and masked leaves cost more than the test scene did.

**Working files** (temporary): `/tmp/claude-1000/s/149038344333/scratchpad/optics/snell166.py`, `/tmp/claude-1000/s/149038344333/scratchpad/optics/chain.py`, `/tmp/claude-1000/s/149038344333/scratchpad/optics/chain2.py` and `/tmp/claude-1000/s/149038344333/scratchpad/optics/floor.py`, with results beside them.

# Independent check, 23 Dec 2026

**Confirmed**
- Part A optics, recomputed from Snell's law with separate code: the k table (within 1 px or so), 1.36 as the working value, 92 px at 1 m, 78 px with no refraction, 12 cm of missing slide, 48.6 and 61.8 degrees, side pane widths and mirror depths, eye heights (within 1 cm), lamp falloff, shimmer blur, ripple rates and heights.
- Engine source for: Substrate off, transparency drawn in instance order, AVBOIT off for non-Nanite, thin-edge setting off, 128 px light patterns, MegaLights needing hardware ray tracing, the 15% cost of the clip plane, Nanite foliage experimental, skinned Nanite on, the bone provider and its one other user, no lighting channels in the fog.
- The main code claims in C1 and C3, including which shader files bake which value, the ignored exhibit argument and the fixed 32-byte check at both ends.
- The banding table matches the author's output files. The reference photograph exists under CC BY-SA 4.0.

**Corrected**
- The P4000 is not refused by Unreal; an old driver only raises a pop-up. The one-card plan needs another reason, or a test.
- Sorting must happen in the engine plug-in, not by the order Python sends.
- Jellies on lit blue would save a poster.
- The per-instance cap is known: 255.
- Life size needs the recorded picture width fixed, and the eye blend changed.

**Unproven**
- Two 1440p views in about 16 ms, and 5.3 to 7.0 GB. Nothing has run on the 4060.
- The mirrored strip's seam and cost, and Lumen bounce across the pane.
- That mid-pane height looks natural on a TV hung 2 m up.
- The visible size of any banding: the test is x265 on still gradients, with stand-ins for the deband and the browser.
- "Production-ready" dates and other rows marked R were not checked.

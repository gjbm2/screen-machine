# Jellies, the third look: the camera and the water between

1 Jan 2027. A study. No file of the scene was changed, no Unreal job was queued, nothing is committed.
For the owner's words of 1 Jan on the still `renders/unreal/jellies_look_n3/0000.png`: "still doesn't look very realistic -- too synthetic ... MUCH more sophistication is required".
This note covers one part of that: what a lens, an eye and the water do to the picture. It does not cover how the animal itself is drawn.
**The water stays black** (owner, 27 Dec). Nothing here lifts it: measured in section 3.

Marks. **V** = I measured it or read it myself. **R** = from memory of a source I did not open. **G** = my reading or reckoning.
For Unreal: **source** = read in the 5.9 source on this machine (`C:\Users\Greg\sm-aquarium\engines\UE_5.9`), **to try** = not known until tried.

Pictures and scripts: `C:\Users\Greg\sm-aquarium\renders\check_jellies_look3_camera\` (46 files; `scripts\` holds what made them).
Working copies: `/tmp/claude-1000/s/881950641706/scratchpad/jl4/camera/` (a reboot may clear it). The owner's target and the downloaded photographs are in neither.

## 0 In short

1. **The largest gap is brightness, and it is free to close.** In a real photograph of a group the animals' bodies are 20 times apart in light. Ours are 1.9 times apart. The world already works out the lamp and the water; the shader flattens them on purpose (`Lamp.y` 0.5) and the grade flattens them again.
2. **A person's eye gives almost no blur in this tank.** Worked out for a 6 mm pupil at 1.5 m: at most 3 to 6 pixels in 4K across the whole depth. Tried: nobody could see it. So depth of field is not something "the eye would do anyway".
3. **Blur that shows is a lens's, and a little of it helps a lot.** With an opening five times the eye's, far animals stop being line drawings: their lines merge into soft tone and they sit behind the near ones. It must act only on far animals. Near ones must stay untouched: their fine detail is already at the target's level (0.18 against 0.185).
4. **The halo in real pictures is short.** The target has none. Photographs lose it within 1 to 2 % of the picture's width, and most of it is focus, not glow. A faint, tight one (3 to 4 % of the light, within 12 pixels) takes the cut-out edge off. A wide one greys the water.
5. **Not for us:** grain, veiling glare, motion blur, big out-of-focus discs, the engine's own depth of field.
6. **In Unreal:** the dimming is shader text, the halo is the bloom that already runs, and the blur is a small pass of our own that uses depth the animals already write. Only the blur costs anything.
7. **What this does not fix.** The animal in focus is still a drawing of lines. No lens effect supplies the soft tone inside the target's gel. That is the other studies' part.

`sheet_deep_whole.png` is the one picture to look at: the tank as drawn now, and the same with items 1, 3 and 4.

## 1 What was measured

**The owner's target** (V; 554 px, one animal, a close-up).
- Its outline rises in one pixel, with a darker pixel just outside: it has been sharpened.
- No halo. The water is 0.062 one pixel out, 0.069 at 5, 0.065 at 20: flat.
- 40 out-of-focus discs in the water: 1.3 to 7.8 % of the picture's width, middling 3 %. Flat-topped, 1.2 to 3 times the water round them. On our 4K screen that would be 50 to 300 pixels each.
- About 780 sharp specks. Grain 0.8 of a code. 0.5 % of pixels at 250 or more. Nothing clips.
- Its water is not black (middling code 48). Ours is black by ruling, so its haze is not copied.

**Four real photographs** (V; board pictures 4, 7, 8, 9 from Flickr, 1,024 px wide; lengths below are pixels of such a picture).
| | real photographs | our still |
|---|---|---|
| Brightest body against dimmest, in one picture | 22 times (4, nine animals); about 20 (9, three animals, one small and far) | 1.9 times |
| Outline, from 90 % to 10 % of its light | 3.5 to 5 px in focus; 8 to 15 px out of focus, which is 4 to 15 % of that animal's width | 1.6 to 1.8 px (the method cannot read less than 1.5) |
| Light outside the outline, share of the rim's | an animal in focus: 1.5 % at 2 px, none at 4. Out of focus: 25 to 35 % at 2 px, 15 to 20 % at 4, 3 to 15 % at 8, under 10 % at 12, none past 24 | 0.1 % |
| The same, over-exposed neon ones (7, 8) | 2 to 5 % as far as 24 to 48 px | |
| Pixels at 250 or more of 255 | 0.3 to 2.6 % | none; 99.9th percentile 0.69 of full |
| Grain in the dark | 0.1 to 0.9 of a code | 0.5 (the grade's own dither) |

Scripts: `measure_target.py`, `measure_group.py`, `measure_edge.py`. The photographs are small JPEGs: trust the ratios.

**How fast our own animals move** (V; `speeds.py`, the scene's world, 2 s at 60 a second). On a 4K screen a point of an animal moves 0.6 to 0.8 pixels a frame in the middle, 2.3 at the 99th percentile, 3.2 at most. Specks 0.16. A half-open shutter smears by half of that.

**A person at the glass** (G, arithmetic). The screen is 1.65 m wide at the glass and the eye 1.5 m back (`still.json`), so one 4K pixel is one arc minute. Blur disc = pupil x the difference of the two distances in dioptres.
| pixels of blur in 4K, sharp from the glass to 0.45 m | at 0.6 m | 0.8 m | 1.0 m | back wall 1.2 m |
|---|---|---|---|---|
| an eye, 6 mm pupil | 0.8 | 1.6 | 2.4 | 3.0 |
| 15 mm | 1.9 | 4.1 | 5.9 | 7.5 |
| 30 mm (a 50 mm lens at f/1.7) | 3.8 | 8.2 | 11.8 | 14.9 |

An eye that looks at the glass sees the back wall 6 pixels soft, and that is its worst case. Real water would make the tank look a quarter shallower still.

## 2 Which of these belong to a person standing at a tank

| Effect | In the target | In photographs | A person's eye | For us |
|---|---|---|---|---|
| Far animals dimmer | one animal only | very strong, 20 times | yes: it is the lamp and the water, not the eye | **Yes. First.** |
| Far animals softer | background only | yes, 4 to 15 % of a bell | hardly: 3 px | **Yes, mildly, far ones only.** It stands in for what a flat screen cannot give (two eyes, moving the head) |
| Glow round bright parts | none | short | the eye makes its own in front of the TV, for real | **A faint tight one.** Never a wide one |
| Specks as discs | yes, large | a few | no | **No.** A macro lens's mark. Kept as an option |
| Soft top of the highlights | yes | yes | n/a | **Already there** (the grade's curve). But see below |
| Grain | 0.8 of a code | under 1 | no | **No** |
| Veiling glare | its water is lit | black | a little | **No**: it lifts black |
| Motion blur | none | picture 9 has streaked specks | no | **No**: under a pixel |

- Why not more blur: blur tells the eye how big and how far a scene is. Added blur makes a full-size scene look like a small model (Held, Cooper, O'Brien and Banks, "Using Blur to Affect Perceived Distance and Size", ACM TOG 29(2), 2010; V, abstract and summaries only). Ours is meant to be life size.
- Why so little glow: an eye in a dark room puts its own halo round a bright thing (Spencer, Shirley, Zimmerman and Greenberg, "Physically-Based Glare Effects for Digital Images", SIGGRAPH 1995; V, abstract only). The TV is really bright, so the viewer's eye does this itself. Drawing it as well doubles it. What is left to draw is the tank's panel and the water (G).
- The top of the range: only 0.8 % of our picture passes the point where the HDR pass opens up (0.6 of full), and nothing reaches 250. The photographs have 0.3 to 2.6 % there. So the roll-off is fine, but little ever reaches it. That is exposure, the look's own study.

## 3 The prototype

**How.** The processor check's own functions drew each of the still's twelve animals alone, before the grade, from a frozen copy of the shaders as they stood at 17:37 (`layers.py`). Their sum through the grade matches the Unreal still: 97 % of lit pixels in common, the same mean light. Each animal's true distance comes from `assets/jellies/still.json` (the still shows the north screen's twelve, 14 to 80 cm behind the glass). So every effect acts on one animal's own light by its own distance (`proto.py`). Pictures are 2560 x 1440; pixel figures in this note are for 4K.
Strengths: **A** what a person's eye gives; **B** a lens of 25 to 30 mm; **C** as the photographs.

| Picture | What it is | What I saw |
|---|---|---|
| `sheet_dim.png` | lamp and water at the power 0.5 (now), 0.75, 1 (as the world has them), 1.5 | At 1 the animals near the lamp lead and the rest step back: a picture with a top and a bottom. At 1.5 the low ones are ghosts |
| `sheet_dim_domain.png` | dimming the light against dimming the optical depth | See section 4a |
| `sheet_focus_asis_A.png` | the eye's blur | No difference I can see |
| `sheet_focus_B_C.png` | a lens, and as the photographs | B: the far animal's lines merge into tone, its outline softens, it reads as behind. C: both animals are mush |
| `sheet_halo.png` | 4 % within 12 px; 12 % with a tail to 60 px | A: a faint glow that hugs the rims. B: a grey veil |
| `sheet_specks_asis_B.png`, `sheet_specks_A_C.png` | specks spread over their blur disc, light shared out | A: as now. B: the far ones nearly vanish. C: faint discs. Ours are dim to begin with, so a disc has little light to share |
| `sheet_grain_veil.png` | grain of 3 codes; a veil of a tenth of the mean light | Grain reads as static on black. The veil turns the water grey-blue (code 17) |
| `sheet_whole_together.png`, `sheet_top_asis_A.png`, `sheet_top_B_C.png` | all together, A, B, C | A is almost the picture we have. B has depth. C looks like a photograph and has lost most animals to blur, the nearest too |
| `sheet_still_whole.png` | our still, now and proposed | |
| **`sheet_deep_whole.png`, `sheet_deep_crops.png`** | five animals moved so that the twelve span 7 cm to 1.12 m; now and proposed | **The clearest.** Now: twelve stickers on black, all alike. Proposed: two lead, the middle ones step back, three are soft ghosts. In the crowded group the rear animal reads as behind, where now it is a tangle of equal lines |
| `sheet_inshader_A.png`, `sheet_inshader_B.png` | the blur done inside the animal's shader | See section 4c |

**Proposed** (`33_deep_proposed.png`, `30_proposed.png`): lamp and water at the power 1, acting on light; everything from the glass to 0.45 m fully sharp; behind that a blur disc that grows to 8 px at 0.8 m and 15 px at the back wall (30 mm); the halo A; specks left as points, under the same rules.
- Measured on it: body brightness 4.2 times apart (was 2.1). More than 120 px from anything lit, every pixel is still 0. Within 10 px of an animal the water rises by 2 codes. The near animal's fine detail 0.15 (was 0.18): the halo costs that, so 3 % may be better than 4.
- In the world after 40 s, 12 of 24 animals are nearer than 0.45 m, 6 lie between 0.45 and 0.6 m (under 4 px of blur), 6 beyond (4 to 12 px). If that is too many soft ones, start the blur at 0.6 m.

**Honest limits.** Stills only: nothing moving was looked at. My first proposal was sharp only to 0.30 m, and it halved the fine detail of the hero at 0.45 m before I measured it. Strength B is a taste, not a fact: the owner has to see it on a TV. Beside the target (looked at, picture not kept) the proposed version gains depth behind the sharp animal and nothing in the sharp animal itself.

## 4 Three findings about how the shader does it today

**a. It dims optical depth, not light.** `jellies_place.hlsl` puts the lamp and the water into `Tell.x`, which multiplies what each sheet adds, and the grade then takes `1 - exp(-1.25 x sum)`. A thin body dims in step. A rim line that was saturated hardly dims: depth 3 times 0.36 is still 0.74 of full light, where water would leave 0.35. So a far animal keeps bright lines over a faded body, which is the wire look (`sheet_dim_domain.png`, right).
The fix, for the parts that saturate (lines, rims, hairs, gonads: `S` and `O` in `jellies_light.hlsl`): `s' = -ln(1 - T x (1 - exp(-1.25 s))) / 1.25`, with T the dimming. The gel (`G`) stays as it is: its sheets add and take away, and it is thin, where the two ways agree.

**b. A widened line keeps its depth, not its light.** `gain = gain * wide / seen` (the one-pixel rule, and the far-off widening). A line of depth 3 spread over 8 pixels gives 8 pixels of 0.37: three times the light a lens would leave (0.98 shared over 8). The same formula as in (a) mends it, with T = `wide / seen`. It matters only for lines bright enough to saturate.

**c. Blur inside the shader does not reach.** Tried on a private copy (`scripts/shaders_coc/`): every line's footprint widened by the animal's blur disc, widths added as squares.
- Up to about 2 px it holds, and it is nearly free. But it is another effect than a lens: lines fade into their mean, and every outline stays hard, because an outline is the edge of the mesh.
- At lens strength it fails: rings flood into blobs, insides go soft inside hard outlines (`sheet_inshader_B.png`).
- My first try added the widths plainly, not as squares, and over-blurred by half; and the arms went dark, because `S *= min(1.0, 0.25 / max(fq, 0.001))` read the widened footprint. Both are traps for anyone who raises `soft_`.

The builder's `soft_` today is of this kind and small (at most 2.5 px more at the very back). It can stay, or go once a real blur exists.

## 5 In Unreal 5.9

**What the engine does with our materials (source).**
- Ours are additive, unlit, two-sided, in the "After DOF" pass, with "Output Depth and Velocity" on by default (`aq_jellies.py:149-150, 160, 178`; whether the live level was built so: to try).
- `Material.h:1118`: with that switch "translucent materials will output motion vectors and write to depth buffer in velocity pass". `Material.h:534`: not where Opacity is under the clip value. So the nearest sheet of an animal writes its depth and its movement, one value a pixel.
- That pass runs after the see-through things are drawn (`DeferredShadingRenderer.cpp:4025-4038`), into the scene's own depth.
- It runs for us although nothing uses movement (FXAA, motion blur off): `r.VelocityOutputPass` is 0 by default, and then velocities are always drawn (`VelocityRendering.cpp:33, 357-364, 847`). The project's `DefaultEngine.ini` does not set it (V). So the animals are probably drawn twice today, once for nothing: to try, and to time.
- Order of the post passes (`PostProcessing.cpp:982-1075, 838-843`): depth of field, which also lays the "After DOF" picture over the scene unblurred; then motion blur; then our grade ("before bloom"); then bloom; then FXAA. So the bloom works on the graded picture, before the HDR pass opens the top.
- A post material can also be placed on the "After DOF" picture alone (`BL_TranslucencyAfterDOF`, `PostProcessing.cpp:914, 1048-1075`): that picture holds only the animals and specks.

**Dimming.** Shader text and two numbers. No cost. `Lamp.y` 0.5 to 1, `Depth.w` down to about 0.63 so the brightest animal stays where it is, and the formula of 4a. The first two can be seen at once with `--vector`.

**Halo.** The bloom already runs (0.04, on every pixel; the level sets no sizes, so they are the engine's own, which reach far across the picture: R). Retune it: the first one or two of its six sizes only, small (`Bloom1Size`, `BloomSizeScale`, `Bloom1Tint` .. `Bloom6Tint` exist: source; the values: to try). No new cost. It will read the brightest rims a little low, because it runs before the HDR pass: accept that.

**Blur: three ways.**

| Way | What it takes | What goes wrong | Cost on the P4000 |
|---|---|---|---|
| **The engine's depth of field** | Animals moved to "Before DOF", or left where they are: with it on, the engine itself moves "After DOF" objects lying beyond twice the focus distance into the blurred pass (`r.Translucency.AutoBeforeDOF` 0.5 by default, "Experimental"; `SceneRendering.cpp:590, 3037`; `BasePassRendering.cpp:2063-2100`) | That switch is per object, by the middle of its bounds, all at once: all animals are one instanced object, and one that crosses the line would jump. The blur is of optical depth, not light (4b), and of signed values (the gel takes away): to try, likely wrong. It is built to be cleaned by the smoothing over frames that this scene turned off | Not measured. It gathers at half size and then takes 24 to 32 samples a pixel at full size where things are slightly soft (`DiaphragmDOF.cpp:36, 134`). My reckoning 2 to 4 ms: more than the card has |
| **Inside the animals' shader** | `soft_` as a true blur disc | Section 4c: fine to 2 px, hard outlines, fails beyond | Nothing |
| **A pass of our own** (proposed) | In the grade material, before its curve: 12 to 16 taps round each pixel, each tap spread by its own blur disc from the scene depth; taps turned to light, averaged, turned back | One depth a pixel: where a near animal lies over a far one, the far one stays sharp inside the near one's outline. Black water has the far wall's depth, so it must gather too, all of the picture | Not measured. My reckoning 1 to 2.5 ms at its present size (0.77 of 2,160 lines), 0.5 to 1 ms on the 4060 at 4K. If too much: the same at half size as a pass in the plug-in, like `SMHdr.usf`; or fewer taps on that card |

Drawing a far animal several times, each a little shifted, is a fourth way. Four copies show as four; eight double the paint of this scene. Not proposed.

**Specks.** They write depth too, so our own pass softens the far ones with no more work. Discs like the target's would be the speck shader's own job (its quad grown to the disc, its light shared out): cheap, and not proposed.

**If anyone turns the engine's depth of field on for another reason:** set `r.Translucency.AutoBeforeDOF` to -1 first, or far animals change pass by themselves.

## 6 The first three Unreal experiments

1. **What is already there, and what it costs.** On the still's level, show the scene depth as a picture: the animals and specks should be in it. Then time a frame on the P4000 with the materials built with and without velocity (`materials(..., velocity=False)` exists). If the depth is there, experiment 3 can be built. If the blur is not wanted, turning the switch off gives that time back.
2. **Dimming and halo, no new pass.** `jellies_still --steps level,still --vector Lamp=1.0,1.0,0.4,0 --vector Depth=0.75,0.45,1.10,0.63`, beside `01_dim_B_depth_domain.png`. Then the formula of 4a in the shader, beside `01_dim_B.png`. Then the bloom's sizes, beside `04_halo_A.png`: more than 120 px from any animal the water must still be 0.
3. **The blur in the grade material.** Sharp to 0.45 m, 30 mm, at most 15 px in 4K. Time it on both cards at their own sizes. Look at a still beside `33_deep_proposed.png`, then at a moving clip of an animal swimming from front to back: the change must never show as a step.

## 7 Numbers to start from

| What | Start | Range to try |
|---|---|---|
| Lamp and water, as a power (`Lamp.y`) | 1.0 | 0.75 to 1.5 |
| Sharp from the glass to | 0.45 m | to 0.6 m |
| Blur disc beyond it | 30 mm x the difference in dioptres, over a pixel's angle | 15 to 30 mm |
| Most blur, in 4K | 15 px | |
| Halo | 3 to 4 % of the light, within 12 px in 4K | none beyond 30 px |
| Grain, veil, motion blur | none | |

## 8 Not done, and not sure

- Nothing was tried in Unreal, in HDR, on a TV, through the stream, or moving.
- Every cost in section 5 is a reckoning. None is measured.
- Whether a post material sees the depth the animals write: read as likely, not tried.
- Whether strength B reads as a tank or as a filter when it moves. My stills say a tank.
- The water's own scattering (a sharp picture under a wide faint skirt: R, from memory of ocean optics) is not in the prototype. In black water it would mostly lift black, so it was left out.
- The TVs' own glow round bright things on black (panel and viewer's eye): G, not measured. It is one more reason to keep the drawn halo small.
- The target's look inside the sharp animal is outside this note.

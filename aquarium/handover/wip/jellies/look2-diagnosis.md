# Jellies, the second look: why ours differs from the owner's picture, part by part

1 Jan 2027. Diagnosis only: no file of the scene was changed, no Unreal job was queued, nothing is committed.
The owner's picture: `C:\Users\Greg\sm-aquarium\review\jelly-target.png` (his; never in the repo). Ours: `renders/unreal/jellies_black27/0000.png`.
**The water stays black** (owner, 27 Dec). Nothing below touches `jellies_water.hlsl` or adds a backdrop.

Classes: **(A)** the pixel or vertex shader and material numbers, on today's meshes and points. **(B)** new or finer meshes on today's points.
**(C)** more or other points from the world (the contract changes). **(D)** the simulation.

## 0 In short

Most of the distance is class A. The animal has the right parts in about the right places. What is wrong is how its light is shared out, its one colour, and three drawings (rings, lines, arms).

1. **Everything is one scalar times one colour.** `jellies_light.hlsl:67` returns `Tint.rgb * I`. The lamp's cobalt (0.04, 0.15, 1.0) carries 0.19 of the luminance a white of the same top channel has. To look bright it is pushed until blue is full, and then the grade turns it white. So the picture has two colours only: cobalt, and burnt white.
2. **The light is in the fills, not in the lines.** Measured before the grade on one animal (section 1): gel 0.05, skin 0.03, under sheet 0.04, arms' sheets 0.04 and the rim threads' veils 0.08 of mean light, against canals 0.007 and the rim's line 0.003. The picture is the other way round: a faint body and bright fine lines.
3. **One exposure cannot fit all animals.** An animal's light runs from about 0.27 (bottom, back) to 2.0 (under the lamp, at the glass), and by day the service multiplies the animals by 2.2 more. Near the lamp half of an animal is past the grade's white; with the day's boost three quarters.
4. **Three parts are drawn as something else:** the arms are deliberately torn into streamers, the fringe is deliberately one silky skirt in 28 locks, and the canals are 16 wide wandering streaks.

A trial with numbers only (no shader text changed) already gives a clear dome, a crisp margin and separate hairs: `numbers_only_pale.png` (section 1). It does not give the peach rings, the fine lines or ribbon arms: those need the shader's text, and the arms a finer mesh.

## 1 What was drawn for this note

With the processor's check (`aquarium.tools.jellies_shader_check`'s own functions, through `builder_cpu.sh`): animal 10 of the page's kept moment (`~/.local/share/screen-machine-jellies/page/moment-a.npz`), crown up, seen from the side as in the owner's picture, bell 800 px across, light 0.8. Each part alone by setting the other parts' numbers to 0 (`--set` vectors). Pictures and the script: `C:\Users\Greg\sm-aquarium\renders\check_jellies_look2\`.

| part alone | mean | 90th | 99th | most | what it is |
|---|---|---|---|---|---|
| all | 0.270 | 0.489 | 1.65 | 5.1 | |
| rim threads (skirt) | 0.081 | 0.222 | 0.92 | 4.4 | 30 % of all the light |
| gel | 0.050 | 0.175 | 0.28 | 0.41 | |
| arms' sheets | 0.038 | 0.126 | 0.30 | 1.0 | |
| under sheet, its ground | 0.037 | 0.114 | 0.24 | 1.5 | |
| outer skin | 0.029 | 0.079 | 0.12 | 0.42 | the only part that shows the dome |
| rings | 0.025 | 0.001 | 1.01 | 4.7 | |
| canals | 0.007 | 0.025 | 0.09 | 0.30 | |
| rim, drawn in the sheet | 0.006 | 0.015 | 0.10 | 0.99 | |
| arms' loose threads | 0.005 | 0.015 | 0.07 | 0.18 | |
| rim's line (ribbon) | 0.003 | 0.005 | 0.10 | 0.57 | |

Blue, before the grade, over the animal's own pixels. The grade starts turning a colour white at 0.55 and the HDR pass opens its top from 0.78.

| the same animal at | over 0.55 | over 0.78 |
|---|---|---|
| light 0.32 (bottom or back of the tank) | 1.5 % | 0.6 % |
| light 0.8 (the moment's) | 7.4 % | 3.6 % |
| light 2.0 (under the lamp) | 50.7 % | 30.1 % |
| light 2.0 and the day's 2.2 | 77.5 % | 70.9 % |

`lamp_low_mid_high_day.png` shows the four. The third is the top animals of our Unreal still: white inside, and a flat cobalt band where only gel and skin lie.

The Unreal still itself (2560x1440): 11 % of the picture is lit. Of those pixels 24.5 % have blue at 200 or more of 255, 4.1 % at 250 or more. Below 160 the colour is the lamp's own (red 0.23, green 0.43 of blue); above 220 it is near white (0.78, 0.83).
The owner's picture: 0.5 % of it is at 250 or more. Inside the bell about (126, 167, 190), margin about (240, 240, 246), rings up to (220, 214, 217) over a cooler ground.

Each lit pixel is painted some 20 times or more today (the check: 2.0 paints for each pixel of a picture in which 8 % is lit), most of them the skirt's veils.

Not done: nothing was drawn in Unreal, nothing moving was looked at, and the numbers-only trial is one animal at one angle.

## 2 The differences, one by one

### 2.1 The bell: flat fill, burns to white, the dome's shape lost, dark holes and smears

**What draws it.** Two open sheets (`jellies_export.py:118-122`: outer skin 20 rows, under sheet 12 rows, 128 round), placed by `JELLY::bell` (`jellies_move.hlsl:39-69`) from the world's 32 x 10 points. Light in `jellies_light.hlsl:10-49`:
- outer skin, line 15: `Power.x * (0.026 + 0.03 * mott * r) * lerp(1, streak, r * 0.5) / sqrt(c*c + 0.07)`;
- under sheet, lines 17-32: its ground, the canals, a rim band, all `/ sqrt(c*c + 0.06)`;
- the gel, lines 44-45: every sheet adds or takes away its distance from the eye, so the sum is the way through the gel, times `Gel.y` 0.66 a radius;
- line 67: `Tint.rgb * clamp(I, -2, 4) * Tell.x * Body * Glow * Depth.w`.

**Why it comes out as it does.**
- *Flat fill.* Five layers of about the same strength lie over each other and add: gel, skin, the under sheet's ground, the arms' sheets and the skirt's veils (table above). None leads, and nothing inside the outline is dark. Two noises are laid into the fills as well (`mott`, `streak`, line 14): soft 4 to 9 bumps across the bell and 289 round it. They are the "smears".
- *Burns to white.* Three things, each enough alone for some animals:
  1. the lamp: `world/jellies.py:112` lets an animal's light reach 2.0, and `jellies_place.hlsl:73` multiplies by `exp(-0.75 x depth)` and for arms and threads by up to e (`exp(rise)`, line 71). Front top 2.0, back bottom about 0.27;
  2. by day `service/glow.py:30` sends `Body` 2.2 (`DAY`): the still was made at 1;
  3. the grade: `jellies_grade.hlsl:5-6` moves every colour towards white from 0.55, by up to 72 %; line 7 then rolls off with `1 - exp(-1.25 v)`. Blue 1.0 is already 217 of 255, 2.0 is 245.
  And single parts are far too strong for any exposure: the rings reach 4.7, the skirt's roots 4.4 where many threads line up at the outline.
- *The dome's shape lost.* Only the outer skin shows the dome, and it is the weakest fill (mean 0.03). Its edge term stops at 3.8 times (`+ 0.07`), spread over a wide band, so there is no fine bright line at the silhouette. The far wall shows through as strongly as the near one: nothing dims a sheet seen from behind, though the shader knows which side it sees (`Front`, used only for the gel's sign, line 45).
- *Dark holes.* Not holes in the mesh (the check counts 0.14 % of bell pixels with a wrong side). Where only gel and skin lie the light is 0.2 to 0.5 and stays cobalt; where the under sheet, the arms and the skirt lie over it, it passes 0.55 and goes white. The grade's step from cobalt to white makes a factor of two look like a hole. See the third panel of `lamp_low_mid_high_day.png`.
- *Ragged lower edge.* `Fold.y` 1.0 (`jellies_export.py:39`) through `NOISE::edge` (`jellies_noise.hlsl:16-19`: 8 lobes, a notch of 5.5 % between, 3 % noise) and the pleats (`jellies_move.hlsl:31-35`). The rim's line shows it as spikes (`parts_gel_skin_rimline.png`, right). The picture's margin is one smooth line with shallow scallops.

**What would have to change. (A)**
- Numbers: `Gel.y` 0.66 to about 0.3; `Gel.x` 0.17 to about 0.11 (the picture's gap between outline and inner sheet is about 0.11 of a radius; it is also in the rest shape, `jellies_export.py:121`, which only sets bounds); `Depth.w` down so that a middling bell's inside sits at 0.05 to 0.15; `Fold.y` to about 0.3.
- The shader's model: take `mott` and `streak` out of the fills; give the skin a sharp edge term of its own (a smaller floor than 0.07, about 0.01, on a low ground) so the silhouette is a line; dim what is seen from behind (`Front` < 0) to a third or so, on the under sheet's drawing only, never on the gel's distance, which must keep adding up.
- The lamp across animals: compress it where the shader takes it in, `jellies_place.hlsl:70-73` (for example the square root of the world's number, and `rise` held to half a stop). That keeps "near the lamp brighter" without the burn, and leaves `world/jellies.py` alone.
- The day's boost: `glow.py:30` is the service's and live. With a pale body 2.2 is far too much. Either a smaller number there (a live file: section 5) or the material takes less of `Body`.

### 2.2 Colour: one cobalt hue for everything

**Cause.** One scalar `I` for every part, times the lamp's colour: `jellies_light.hlsl:67`. The colour is `MPC_Jellies.Tint`, built at (0.0402, 0.15, 1.0) (`aq_jellies.py:35`, `jellies_export.py:47`) and sent by `service/glow.py` (`LIGHT` 0.58, hues 218 to 286: always a saturated blue or violet). The only other colour is the grade's white.

**Change. (A), the shader's model.** The pixel shader returns a colour, not a scalar: a pale body (white pulled a quarter to a third of the way to the lamp's colour, so the drift still reads as a cast), the rings in a warm peach of their own (about 1.0, 0.62, 0.45, hardly pulled by the lamp), the margin and hairs nearly white. Do the mixing in the shader, from `Tint` as it arrives: then `glow.py` and the lamp's setting stay as they are and no live file is touched. The specks keep the lamp's colour (`jellies_speck_light.hlsl`).
The grade's pull to white (`jellies_grade.hlsl:5-6`) has nothing left to do for a pale colour; keep it for the specks, or raise its 0.55.
A pale colour gives four times the luminance for the same top channel, so every power comes down by about that much first.
**For the owner's earlier words:** "one hue at a time" (the film, `jellies.md` "The film to match", 6) and the lamp's slow drift both survive as the cast. Peach rings are a second hue by his picture.

### 2.3 The rings: small blurred white rings

**What draws them.** `jellies_light.hlsl:34-37`: for each quarter a circle of radius 0.12 round the point 0.33 out, drawn as two Gaussians (0.024 wide at 0.6, 0.010 wide at 1.1), cut open towards the middle by `smoothstep(0.225, 0.30, r * cos(a))`, times `Power.w` 1.7, `/ sqrt(c*c + 0.3)`.

**Why soft and white.** The peak is about 2.5 face on and reaches the clamp at 4 (measured 4.7 with the other sheet): five to eight times the grade's white point, so they are white whatever the lamp. The wide Gaussian is a halo half a centimetre across. Then the bloom (`Bloom` 0.13, `jellies_export.py:47`; threshold -1, `aq_jellies.py:213`: every pixel blooms) spreads the white. Small: 0.24 of a radius across; the picture's are about 0.4, a tube about 0.05 thick, drawn as a loop with a crisp edge and a frilled inside.

**Change. (A).** Redraw the shape in the same place in the shader: a horseshoe from about 0.15 to 0.55 of the radius, a band with hard, pixel-wide edges and a fainter inside (a signed distance to a bent capsule, edge by `fwidth`), its own colour (2.2), its power about a sixth of today's so it sits under white. No mesh, no points.

### 2.4 The lines: a few smeared streaks

**What draws them.** `jellies_light.hlsl:19-28`: 16 canals, each forking once (`fork`, line 25), only from 0.42 out, each with two wobbles (`0.035 * sin(9 r) + 0.03 * sin(23 r)`, line 22) and a Gaussian width of 0.008 to 0.012 radii. Plus the `streak` noise of line 17.

**Why.** Sixteen wandering lines 2 to 3 mm wide, at a third of the ground's light (99th percentile 0.09 against the fills' 0.4): they cannot read as lines. `parts_under_canals_rings.png`, middle. The picture has about a hundred or more fine straight lines from half way out to the margin, evenly spaced.
The project's own research says more than is drawn: `research_notes/Aquarium views/jellies-mesh-prior-art.md` section 6, "Fine detail": "16 roots, each forking twice", 60 to 90 spokes each with its own small shift, and "below 3 pixels apart, replace them by their average brightness".

**Change. (A).** In the shader: 8 straight unbranched canals and 8 that fork two or three times (about 100 ends at the margin), no wobble but a small shift each, a width of one pixel held by `fwidth` and dimmed below it, the fade to their mean when they crowd, and the ring canal as the margin's own line. A small baked map (angle by radius) would do the same and is cheap, but the 4060 has under 1 GB free (`WORKING_ON_PC22.md:7`): the formula costs no memory.

### 2.5 The margin's fringe: none that reads, fat streaks

**A fringe is drawn, and it is the brightest thing on the animal** (30 % of the light). It does not read as hairs because it was built as a skirt.
- The mesh: 1,300 ribbons of 7 steps round the rim (`jellies_export.py:48`, `threads()` 62-69, lines 124-129): 18,200 of the near mesh's 34,000 triangles.
- Placed by `JELLY::skirt` (`jellies_move.hlsl:76-102`) between the world's 32 strands of 11 points. Lines 77-79 gather them into 28 locks: each thread leans `Thread.y` 0.8 of the way to its lock's middle. That is the "fat streaks".
- `jellies_place.hlsl:51-58`: each thread is a ribbon turned to the eye, never thinner than 1.5 pixels, and the ribbon is **four times** that wide each side. `jellies_light.hlsl:65` puts a bright core on its middle quarter (3 pixels) and a veil (`Arm.w` 0.12) over all of it (12 pixels). The comment says why: "which makes one silky skirt of them all".
- 1,300 threads round a rim of about 1,200 pixels: less than a pixel apart, each 3 and 12 pixels wide. They must merge into a sheet.
- Length: `T_LEN` 0.6 radii in the world (`jelly_sheet.py:64`, `:1440`), drawn at 0.36 to 0.6. The picture's hairs are 0.2 to 0.35.

**Change.**
- **(A), on today's mesh:** `Thread.y` 0.8 to about 0.1 (no locks); the veil off for the skirt (today `Arm.w` is shared with the arms' loose threads: give the skirt its own); the ribbon 1.5 times its line, not 4; draw one thread in four (the vertex shader folds the others to nothing by their place round the rim, `UV1.y`); draw only the first half of each strand (`s` in `jellies_move.hlsl:80`) so they are short without touching the world; light per hair up, total down. The numbers-only trial did the first two and the hairs separate at once.
- **(B), the proper form:** a mesh with about 320 threads of 8 to 10 steps. It frees some 13,000 triangles and most of the overdraw, which is where the arms' finer mesh comes from.
- Not needed: more strands from the world. 32 strands of 11 points carry the motion; the hairs ride between them.
**For the owner's earlier words:** the film's note 5 says "the fringe hardly shows ... ours was heavy hair", and the locks were put in on 24 Dec beside his first still (v11). His new picture shows a clear, even fringe of separate hairs. Fine and separate answers both; heavy or locked answers neither.

### 2.6 The arms: short smoky wisps, no ribbon, no frill

**What the world gives.** Four sheets of 28 points along by 5 across (`jelly_sheet.py:41`), 1.5 to 3.25 radii long (`LEN` 2.5 times 0.6 to 1.3, lines 57, 294), about 0.35 to 0.5 of a radius wide half way down, narrowing to about 0.15 at the tip (line 298). Its edges are up to 60 % longer than its middle (`frl`, line 309), so the sheet does ruffle in the simulation, but with 28 points along a ruffle cannot be shorter than 0.2 of a radius.
So the length and the width of a ribbon are there.

**What the drawing does with it.**
- `JELLY::arm` (`jellies_move.hlsl:106-130`) fits a curve that passes *near* the points both ways (`near_`, line 110): a ruffle two points long keeps a third of its height. Then one sine of frills, 0.045 of a radius high, about 7 along an arm, only at the edges (`Fold.z`, `Fold.w`, lines 123-129).
- The pixel shader then **tears the sheet up on purpose** (`jellies_light.hlsl:50-62`, comment: "whole near the mouth, further on torn into streamers that end each at its own length"). From a tenth of the way down the sheet is cut into about five strips (`u`, `strip`, lines 54-57), each ending somewhere between half way and the tip (`gone`, line 58), and only 7 % of the whole sheet is kept under them (line 59). The hem's line wanders up to 58 % inward (`e`, line 53) and is lit at 0.14; the light falls by 60 % to the tip (line 61). Twelve loose threads an arm hang beside it (`jellies_export.py:138-143`).
- What is left of four such arms, adding over each other and over the bell with no edge stronger than its ground, is smoke. `parts_skirt_arms.png`, right: a broad tube at the mouth, then thin streamers.
- The mesh: 72 steps along by 10 across an arm (`jellies_export.py:48`): 10 steps a frill today, too few for fine ones.

This was asked for at the time: "wispier and more floaty" (v4), "drawn as torn streamers with loose threads; Unreal's arm material needs the same" (v5), and the film's "sheer veils ... ruffles few, soft and uneven". **The owner's picture replaces that with whole ribbons and tight frills.** The builder should take the picture.

**Change, in this order.**
- **(A) The pixel shader draws a ribbon:** the whole sheet to its tip, faint; no strips, no `gone`; the hem a crisp bright line at the true edge; folds shown by the edge-on term alone with a small floor, so a fold is a line and the flat of the sheet is nearly clear; the far side of a fold dimmed (`Front`). The loose threads off, or two or three. This alone turns smoke into ribbons on today's mesh and points, and changes nothing in how they move.
- **(B) A finer arm mesh** for the frills: about 200 to 240 steps along, 14 to 16 across, set closer at both hems. Paid for by the thinner fringe (2.5).
- **(A) Frills in the vertex shader**, as the research note has them (section 6: "two or three ruffle lengths, growing with (distance from spine)^1.6. The edge needs about twice the spine's length"): 25 to 30 an arm, up to about 0.08 of a radius, fixed to the sheet so they travel with it and never wave by themselves. Where the world's sheet is stretched straight the frill should flatten: the shader can read that from the points (edge length against middle length between two rows).
- **(A) Pass through the points across the arm** instead of near them, or sharpen a little: today's smoothing was put in for "sharp corners where they bunch" (bf07473d1), so look at bunched arms again.
- **(C), only if the frills then look pasted on:** more points an arm, for example 40 x 7, so the simulation itself carries finer ruffles. The row grows from 1,232 to about 1,800 (the texture holds 2,048), the message from 9.9 to about 14 kB an animal a tick, and the world's step with it. Contract section 0 changes: tell the lead first.
- **(D), not proposed now:** the tip's taper (`jelly_sheet.py:298`) and the arms' length are the world's rest shape. They also set how much water an arm catches, so they change how it trails. Only with a swim check beside the accepted clips.

### 2.7 The water and specks

Not a difference to close. Ours is black with fine specks by the owner's ruling; the picture's teal and its soft discs are its own.

## 3 The HDR grade and the room a pale body would have

**What the grade does** (`jellies_grade.hlsl`, a post material before the bloom; the engine's tone curve is off, `aq_jellies.py:207-219`):
1. from 0.55 on, a colour is moved towards white by up to 72 % (lines 5-6);
2. `1 - exp(-1.25 v)`, then `pow(1/2.1)`, a grain of half a step, and back to linear for the engine's own encoding (lines 7-10). On the screen that is very nearly `1 - exp(-1.25 v)` in light.

| scene light | 0.02 | 0.05 | 0.1 | 0.2 | 0.55 | 0.78 | 1.0 | 2.0 | 3.0 |
|---|---|---|---|---|---|---|---|---|---|
| of 255 | 44 | 67 | 92 | 124 | 183 | 203 | 217 | 245 | 252 |
| screen light | 0.025 | 0.056 | 0.107 | 0.20 | 0.47 | 0.60 | 0.70 | 0.91 | 0.975 |

So it is straight up to about 0.3 and everything from 0.8 to 4 (the clamp) is squeezed into the last fifth of the codes.

**What the HDR pass does** (`Plugins/SMAquarium/Shaders/Private/SMHdr.usf`, `MainPS`, the `Own` branch; `SMHdr.cpp:76`, `:117-131`): a scene without the film curve is taken as SDR at 203 nits up to a screen light of 0.6 (scene light 0.78), and above that its own roll-off is undone by the pass's curve, by the brightest channel, up to the peak (`SMHdr.h:9-10`: white 203, peak 1,000; the record says rims and threads come out at 750, the commit 800). Below the knee nothing changes ("bodies and water as before, within 1 %").

**Today** a quarter of the animals' pixels in the still are at or over that knee (24.5 % at 200 of 255 or more), near the lamp more, by day more again. So HDR opens up whole bodies, not rims and threads.

**A pale body.** Cobalt gives 0.19 of white's luminance for the same top channel; a pale cool white (0.62, 0.80, 1.0) gives 0.78. So a pale body at scene light **0.15** looks as bright as today's cobalt does at the knee (about 26 nits against 22). Placed there:
- up to the knee: 0.15 to 0.78, 2.4 stops, all on the straight part of the curve, for the dome's edge, the rings, the canals and the arms' hems;
- above it in SDR: the last 0.75 of a stop to white, for the margin's line and the hairs;
- above it in HDR: 122 nits to 750 or more, 2.6 stops. From the body to the peak about 20 times (4.4 stops), against about 6 times in SDR.
Nothing in the grade's text has to change for that. Its pull to white stops mattering for a pale colour, and its curve is straight where the body and the lines would sit. What has to hold: no fill over about 0.3, and only lines over 0.78. The HDR pass opens by the brightest channel, so a pale line at the top gets the same peak as today's burnt white.
**Not measured:** any of this in Unreal, in HDR, on a TV, or through the stream.

## 4 What each card has to spare at 4K (the notes' own figures)

- **RTX 4060 (south, adapter 0).** The jellies in 4K: 6.1 ms a frame at 0.58 of the lines and 9.1 ms at all of them (`service/fit.py:27`, 27 Dec). It has settled at **1.0**: all 2,160 lines, HDR, one view (`~/.local/state/screen-machine/aquarium_fit.json`, 28 Dec). A frame at 60 is 16.7 ms: **about 7.5 ms to spare.** Memory: under 1 GB free (`WORKING_ON_PC22.md:7`); what goes live must not grow it.
- **P4000 (north, adapter 1).** 60 frames a second (`wip/one-engine-per-card/README.md`, 27 Dec), settled at **0.77** of 2,160 lines (the same file), and the upscale to 4K alone costs it 12 ms more than drawing at the machine's size (`fit.py`, docstring). The notes hold no ms figure for the jellies on it. Its record names no step that was tried and found too much; it stayed at 0.77 because the next step, 0.88, was not reckoned to fit in 0.88 of a frame. So its room is small: **not known, at most a few ms.** Whatever costs more a pixel there comes out of its sharpness (it steps down to 0.67, then to half).
- **Earlier, both windows on the 4060 at 1,440 lines:** 6.0 to 7.3 ms, then 8.1 ms (`jellies.md`, "The blur" and "Dots", 24 Dec).
- **The world:** a step 2.9 ms middling and about 7 ms the hundredth (`jellies.md`, "Live"); a tick with its message 2.52 ms for 64 rows (`platform/base.md:152`); the contract allows 6 ms and 12 ms for 24 animals. So class C has room at the middle and little at the worst.
- **Where the room is:** the overdraw. Each lit pixel is painted 20 times or more, most of it the skirt's 12-pixel veils, and its vertex shader reads some 30 points a vertex for 1,300 threads an animal. A finer, sparser fringe costs less than today's, on both cards.

## 5 Files the live service reads straight from the working tree: do not edit these in place

(`WORKING_ON_PC22.md:8`: "The service runs the working tree, also when it comes back after a crash: work in a scratch copy, and copy in only what runs and passes.")
- `aquarium/service/world/jellies.py` and `aquarium/service/world/jelly_sheet.py`: the world is a process of its own, started with the scene, so it takes the files as they are at that moment. An edit to `jelly_sheet.py` also makes numba compile again at the next start: a minute or two of frozen start.
- `aquarium/scene/jellies.json`: read by the world at every start (`world/jellies.py:36`; the record names no `files`, so it is the tree's copy, not a published one).
- `aquarium/service/glow.py` (the lamp's colour and the day's 2.2), `aquarium/exhibits/jellies.yaml` (lines, size, render settings, HDR), `aquarium/service/fit.py`, `shapes.py`, `protocol.py`: read when the service starts or comes back.
- `stream_service/plugins/sources/aquarium.py` and `aquarium.presets.yaml`: the renderer's plug-in and the scene's menu entry and settings.

**Not read live,** so safe to edit, but shared by the build session (every Unreal command copies all of `aquarium/unreal/`, so it must compile at all times): `aquarium/unreal/Shaders/jellies_*.hlsl`, `aquarium/unreal/Python/aq_jellies.py`. They reach the screens only through a materials job and the lead's publish.
`aquarium/tools/jellies_export.py` (`LOOK`, the meshes) is read by nothing live; but its output `<workspace>/assets/jellies/*.glb` and `jellies.json` is what the next `bring` or `materials` by anybody imports. A new mesh under work gets another name until the publish.
Drafts without touching the tree: `JELLIES_SHADERS=<folder>` makes `jellies_shader_check` draw shader files from elsewhere; `--set Name=a,b,c,d` and `--tint r,g,b` try numbers; `--fresh` draws the mesh as the exporter would make it now. In Unreal, `jellies_still --steps level --vector Name=a,b,c,d` tries numbers on the still's level with no material build.

## 6 The changes, in order

| # | what | class | where |
|---|---|---|---|
| 1 | Exposure: fills down, lines up, so a middling bell's inside sits at 0.05 to 0.15 and only lines pass 0.78 | A, numbers | `LOOK` (`Depth.w`, `Gel.y`, `Power`, `Arm.z`, `Thread.w`, `Rim`), `jellies_export.py:37-46` |
| 2 | The lamp across animals compressed where the shader takes it in; the day's 2.2 tamed | A (and one number of a live file) | `jellies_place.hlsl:70-73`; `glow.py:30` |
| 3 | Colour: the shader returns a colour. Pale body with the lamp as a cast, peach rings, near-white margin and hairs | A, the shader's model | `jellies_light.hlsl:67` and each part's line |
| 4 | The bell as a clear shell: noises out of the fills, a sharp silhouette line on the skin, the far wall dimmed by `Front`, gel thinner, smooth margin | A | `jellies_light.hlsl:14-17, 30-32, 40-45`; `Gel.x`, `Fold.y` |
| 5 | Rings: larger horseshoes with crisp edges, their own colour, a sixth of the power | A | `jellies_light.hlsl:34-37` |
| 6 | Lines: about a hundred fine straight canals by formula, a pixel wide, fading to their mean when crowded; the ring canal | A | `jellies_light.hlsl:19-28` |
| 7 | Fringe on today's mesh: no locks, no veil, narrow ribbons, one in four, half the length | A | `Thread.y`, `Arm.w`; `jellies_place.hlsl:30-35, 51-58`; `jellies_move.hlsl:77-80`; `jellies_light.hlsl:65` |
| 8 | Arms as ribbons: no tearing, whole faint sheet, crisp hem, folds as lines | A | `jellies_light.hlsl:50-62` |
| 9 | Bloom down (0.13, on every pixel) so lines stay lines; try the picture without the in-frame smoothing, since the lines are already smoothed by the shader | A, render settings | `SCENE["Bloom"]`, `aq_jellies.py:213`; `exhibits/jellies.yaml:15` (live file) |
| 10 | Fringe mesh: about 320 threads of 8 to 10 steps | B | `jellies_export.py:48-50, 62-69, 124-129` |
| 11 | Arm mesh: 200 to 240 along, 14 to 16 across, closer at the hems; with it the fine frills of the vertex shader (2 or 3 lengths, rising as the 1.6th power from the spine, flattening where the sheet is taut) | B, then A | `jellies_export.py:48-50, 130-137`; `jellies_move.hlsl:106-130` |
| 12 | Only if the frills look pasted on: finer arm points from the world | C | contract section 0; `jelly_sheet.py:41` |
| 13 | Not proposed: the arms' taper and length, the threads' length, the bell's depth at rest, the lamp's top of 2.0 | D | `jelly_sheet.py:57, 64, 289, 298`; `world/jellies.py:112` |

1 to 9 are one builder's first pass and need one materials job; 1, 2 and 7's numbers can be seen first with `--vector` on the still's level. 10 and 11 are the second pass. Nothing in 1 to 11 changes a point the world sends, so the swimming is as it is.

## 7 For the keeper to decide or pass on

- The arms: torn streamers were built to the owner's words of 24 Dec and the film. His picture of 1 Jan shows whole frilled ribbons. This note takes the picture.
- The fringe: "hardly shows" (the film) against the picture's clear even hairs. Fine, short, separate hairs are proposed.
- The day's boost of 2.2 (`glow.py`) was made for cobalt in a bright room. A pale body needs less; how much is to be seen on a screen by day.
- By eye the picture's bell is deeper than ours (nearly a half ball; ours rests at 0.42 of a radius and swims as a saucer, as the film showed). That is the world's shape and stroke, class D, and is left alone.

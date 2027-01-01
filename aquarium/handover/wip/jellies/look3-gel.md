# Jellies, the third look: light in gel

1 Jan 2027, evening. A study with pictures drawn on the processor. No file of the scene was changed, no Unreal job was queued, nothing is committed.
For the owner's words on the builder's third still (`renders/unreal/jellies_look_n3/0000.png`): "still doesn't look very realistic -- too synthetic ... MUCH more sophistication is required".
Adds to `look2-diagnosis.md` and the two research notes of today; does not repeat them. The water stays black.

Marks on every claim about Unreal: **[read]** = read today in the 5.9 source on this PC (`C:\Users\Greg\sm-aquarium\engines\UE_5.9`) or in Epic's pages; **[try]** = to be tried first in Unreal, nobody has run it.
Pictures and the three scripts: `C:\Users\Greg\sm-aquarium\renders\check_jellies_look3_gel\` (outside the repo; `cmp_side.png` holds a crop of the owner's picture, so it never goes in).

## 0 In short

1. **The still already adds up optical depth and saturates once. That is why it looks like an X-ray:** light that only depends on how much stuff the line of sight crosses is exactly what an X-ray is. Three things are missing, all about light: a dense part is not yet a *body* (it has no lit side and no dark side), nothing is in anybody's shade, and no part lights its neighbours.
2. **Four terms carry it, and all four are closed formulas on today's meshes and points:** (a) the column, which we have; (b) the sheet's own depth letting the lamp in (a 1950 formula; section 2.2); (c) the bell's shade on what hangs below it and on its own far wall; (d) light scattered twice: dense sheets milky, the gel round a gonad carrying its glow.
3. **They fit the additive, unsorted drawing we have.** The three colour channels stop being a colour and become three running sums (lit depth, depth, lit warm depth); the grade turns them into light in one line. No new pass, no new memory, no sorting. Drawn this way in any order, one animal is within 0.06 to 0.07 (of a full scale of 1) of a proper volume marched in order with real shadows; columns alone are 0.09 to 0.12 off (section 3).
4. **How much each term shows depends on one dial: how dense the tissue is.** With arms as dense as a real moon jelly's under a blue flood (0.26 deep on the flat to 1.7 at the hem), the slab term is the biggest single change: paper cut-outs become shaded ribbons. With arms as thin as the owner's picture (0.13 on the flat), a thin sheet's brightness hardly cares which way it faces the lamp, by the physics, and the terms change the gonads, ring, midribs and hems and little else.
5. **Honest result: my pictures are better lit and still look synthetic beside the owner's picture.** They read as a lit object with a body of gel, not as a drawn veil. What is left is not light transport: the form of the frills, focus and softness, sameness, and that his water is lit, so his animal is also seen by what it hides. Light in gel is a necessary part of the answer and not the whole of it.
6. **Unreal 5.9 has a new thing made for exactly this, off by default:** order-independent translucency from a low-resolution volume of extinction (`r.OIT.Method 1`, `r.AVBOIT.NonNanite 1`) **[read]**. It would give true near-hides-far. It costs a second low-resolution draw of every animal, three targets instead of one and about 185 MB at 4K, and our material would have to stop being additive **[read]**. Not needed for the four terms; a second step, after experiment 2.

## 1 What is there, and what the eye then sees

**The lamp.** A bar of black light above the water along the top front of the tank (`scene/jellies.json` `lamp`: 22 cm over the surface, 15 % of the depth back, aimed 30 degrees back from straight down, 30 % of its light scattered everywhere as `fill`).
- Seen from an animal the lamp is up and towards the glass, and that direction changes a great deal across the tank: 2 to 5 degrees from straight up under the bar, 27 in the middle, 68 at the top of the back wall (worked out from the lamp block for an assumed pane of 1.44 x 0.81 m and a depth of 1.2 m). The world already sends it (points texels 8 to 10).
- It is a bar as wide as the tank: shadows are soft along the tank and sharper from front to back.
- The fill is light from every side: it is what keeps a shaded part from going black.

**The animal.** 95 to 96 % water. Its index of refraction is the water's to the third decimal (1.344 measured on a relative, seawater 1.339 to 1.34; search extract, not the paper itself).
- So its surface reflects a few millionths of the light, ((1.344 - 1.339) / 2.68)^2. **There is no glint of the lamp on a wet skin to draw, and no bending of what lies behind.** Both would be inventions. (The prior-art note's item 7, a faint highlight, is a cue borrowed from glass; the physics does not give it.)
- Everything seen is light the tissue scatters out of the lamp's beam, and perhaps a faint glow of its collagen under the ultraviolet, which behaves the same way. Optically the animal is four stuffs of very unlike density:

| stuff | where | face-on optical depth, "glassy" (the owner's picture) | "milky" (a real animal in a blue flood) |
|---|---|---|---|
| gel (mesoglea), a volume | between the two skins: 0.105 of the bell's width thick at the crown, almost that to three quarters out, then thinning fast to nothing at the rim | 0.03 across the crown, 0.17 along the longest way through (extinction 0.28 a bell width) | 0.14 and 0.8 (1.3 a width) |
| films | outer skin; the under sheet's ground | 0.014; 0.010 | 0.035; 0.045 |
| dense tissue | canals 0.45 on a line; the margin's ring 1.3; arms: 0.13 on the flat rising to 0.35 at the lips, midrib 0.6, hem 1.3; a hair 0.4 across its 0.003 of a width | the same | arms 0.26 on the flat, midrib 0.9, hem 1.7 |
| gonads, tubes | four horseshoes on the under sheet, 0.026 of a width thick | 1.4 across | the same |

These are the numbers of the prototype, fitted by eye and by the anatomy note's table of the owner's picture (its crown, flank, fold and gonad levels). In the shader's terms a depth is v x 1.25 of the grade.
**The gel's density is one dial from glass to milk** (`terms_b.png`, "all, gel off" beside "all three", and my first run). The owner's picture is at the glass end; real moon jellies in a blue flood are at the milk end (anatomy note, conclusion 8).

**What the eye then sees,** in the order of how much of the look each carries:
1. **The column.** Brightness follows how much tissue the line of sight crosses: the bright limb of the dome, a fold as a line. We have this. Alone it is an X-ray: every part equally lit, front and back alike.
2. **Saturation, apart from the camera's.** A thick part cannot be brighter than the light that reaches it. So a dense part is a *body*: it takes the lamp as a surface does, bright where it is turned to the lamp, dim where it is turned away, and it glows when the lamp is behind it only if it is thin enough. A thin film has none of this: its brightness does not depend on the lamp's angle at all (section 2.2's table). Today the shader's depth and the camera's roll-off are one curve, so a part in shade cannot be dense and dim: it just looks thinner.
3. **Shade.** What lies under a dense part gets less light: the arms' roots under the stomach and gonads, the far wall of the bell behind the near one, the hollow side of a bell seen edge-on. This is what gives the light a direction.
4. **Light scattered twice.** Dense tissue is milky (its own scattered light lights it again), and the clear gel round a bright dense part carries a soft glow of it. This is what sets the gonads *inside* the gel instead of painting them on it.
5. **Order.** A near dense part hides a far one. On one animal this turned out to be the smallest of the five (section 3).
6. **The turn of the light** (phase function). Tissue throws light mostly forward, so an animal between the eye and the lamp is brighter than one seen with the lamp at one's back. It is one number an animal, not a pattern on it. With a strongly forward lobe (Henyey-Greenstein, g 0.7) it runs 0.47 at the top front to 0.11 at the top back, 4 to 1; with a second, backward lobe added (0.85 and 0.15, as for sea particles) only 0.49 to 0.32. I do not know which is right for a jelly, and the world's lamp number already does this job. **Leave it out.**

## 2 The model

### 2.1 Three sums and one line
Every fragment of every sheet, of every animal, in any order, adds three numbers:

```
depth  += t                      // t: this fragment's optical depth along the line of sight (the sheet's own, over the cosine; the gel's chord x its extinction)
lit    += t * E                  // E: the light that reaches it, 0..1 (2.2 to 2.4), for everything that takes the lamp's colour
warm   += t * E                  // the same for the gonads only (they do not add to lit)
```

and at the very end, once a pixel:

```
T     = exp(-depth)
k     = depth > 0 ? (1 - T) / depth : 1
light = Tint_pale * (lit * k) + Warm * (warm * k)      // then the camera: 1 - exp(-1.25 x) for each colour, as the grade has it now
```

- This is the emission-absorption integral for stuff mixed evenly along the line of sight: mean light of what is there, times how opaque it all is. It is also what weighted blended transparency (McGuire and Bavoil 2013) and the resolve of Unreal's new method come to when every layer has the same weight: `C = Accum * (1 - T) / Norm` **[read]** (`AVBOITResolve.usf`).
- With E = 1 everywhere it is today's picture wherever the tissue is thin; a dense pile now stops at the tissue's own pale colour, where today it goes on to white. So it can go in first by itself, and the terms can be switched on one at a time.
- It separates the two roll-offs. `1 - T` is the tissue's: a dense part in shade is opaque and dim. The camera's curve then pales what is bright. Thin stays the lamp's hue and dense and bright goes pale, as now; the hue can also lean with `1 - T` (Pelagic's way).
- The gel's signed front and back distances (`Gel.w = 1`) still work: they are sums like the others.
- Specks add their light to `lit` and nothing to `depth`.

### 2.2 The sheet's own depth lets the lamp in (the slab)
For a sheet of face-on depth tau, lit at cosine mi and seen at cosine mv (both taken positive):

```
seen = 1 - exp(-tau / mv)
lamp and eye on the same side:   E = mi / (mi + mv) * (1 - exp(-tau * (1/mi + 1/mv))) / seen
on opposite sides:               E = mi / (mi - mv) * (exp(-tau / mi) - exp(-tau / mv)) / seen      // mi == mv: tau / mv * exp(-tau / mv) / seen
```

This is single scattering in a slab (Chandrasekhar 1950; the first-order term of Hanrahan and Krueger, "Reflection from layered surfaces due to subsurface scattering", SIGGRAPH 1993; from memory, not opened today). The Stanford jellyfish of 2004 drew its tissue with Hanrahan and Krueger's layered surface (prior-art note). For a film it is 1; for a thick sheet lit and seen from one side it is mi / (mi + mv), the law the Moon's face follows; lit from behind it dies away as the sheet thickens:

| face-on depth | lit and seen square on | lit at 75 degrees | lit from behind, square on | from behind at 60 degrees |
|---|---|---|---|---|
| 0.02 (skin) | 0.99 | 0.96 | 0.99 | 0.98 |
| 0.13 (arm, flat) | 0.94 | 0.79 | 0.94 | 0.88 |
| 0.5 (midrib) | 0.80 | 0.48 | 0.77 | 0.61 |
| 1.0 (hem, ring) | 0.68 | 0.32 | 0.58 | 0.37 |
| 2.0 | 0.57 | 0.24 | 0.31 | 0.14 |

- **Read the first row: a thin film's light does not care about the lamp's angle.** The dome's skin will never show where the lamp is. Only density does.
- It needs a normal that means something: the true normal of the frilled arm, and the cosine to the lamp, which `jellies_place` already hands on (`Lit.z`).
- A gonad is a tube, not a sheet: the same idea across its width, the light's way in through the tube from the lamp's side, `exp(-extinction x chord)`. In a shader that is a profile across the band: bright on the lamp's side, falling to the other.
- Skip it under a depth of about 0.05: it is 1.

### 2.3 The bell's shade
The optical depth between a point and the lamp through the animal's own bell, in closed form, once a vertex:
- **From below or from the far wall:** the ray from the point to the lamp against the bell's ellipsoid (one quadratic). Where it leaves through the dome, the wall's whole face-on depth there, over the cosine (held above 0.2): skin, gel by the thickness curve, under sheet, the stomach's blob, the margin's ring, and the gonads by the same horseshoe distance the pixel shader already has.
- **Inside the wall itself:** the part of the wall above the point on the lamp's side: nothing for the skin turned to the lamp, the gel above for a point in the gel, gel and skin for the under sheet; the other way round on the side turned away.
- `E *= (1 - fill) * exp(-that) + fill`, with `fill` 0.3 from the lamp block.
- **Soften thin dense things.** Taken sharp, the ring's shadow is a hard dark line across the arms (`round2_dense_arms/terms_a.png`, "+ lamp shadow"). The lamp is a bar: spread the ring and the gonads to about twice their width at the same mass. Done in the last run.
- Not in it: arms shading arms, arms shading the bell when the lamp is on the arms' side, one animal shading another. The reference has the first two; the difference is small (section 3).

### 2.4 Light scattered twice (fitted by eye to the reference, not derived)
- A dense sheet is milky: `E *= 1 + 0.45 * (1 - exp(-1.5 * tau))`.
- The gel and sheets near a gonad carry its light: they add to `warm` as `1.1 * exp(-d / 0.022)` of their own depth, d the distance to the gonad's centre line in bell widths, times the light that reaches the gonad. The under sheet's shader has d already.

### 2.5 The gel, and the two skins
Nothing new in the formulas: the chord through the gel times its extinction goes into `depth` and `lit` like any sheet, with the shade of 2.3 (the gel under more gel is a little dimmer; in a glassy animal that is a few per cent).
- The thickness curve `0.105 * (1 - u^4.5)` (u 0 crown, 1 rim) gives the owner's picture's gap: 0.10 at the crown, about 0.07 at the flank, nothing at the rim.
- The bright limb of the dome is the skin's column and needs no term of its own: along the top of the prototype's dome the depth peaks at 0.31 at the silhouette and is 0.17 to 0.21 from 4 pixels in, on a bell 340 pixels wide.

## 3 The prototype, and what I saw

**What was drawn.** One moon jelly built from the anatomy note's measures of the owner's picture, as 6.1 million samples, each with its place, normal and optical depth (`jelly.py`). Lamp up and 30 degrees towards the eye, fill 0.3, eye in front. Three views: from the side (crown up, 18 degrees from below, as the owner's picture), from below, and edge-on (crown to the left, lamp on its flank). Bell 340 pixels wide, as in his picture. Each view drawn two ways (`render.py`):
- **Reference:** a volume of 256 cells a bell width; the lamp's light attenuated through everything on its way in; first scattering to the eye plus a blurred second; marched front to back, near hiding far.
- **Sheet model:** section 2, every sample added in any order to the three sums, its light from the closed forms only.
Run through `builder_cpu.sh`, four to seven minutes for the three views. Four rounds; the numbers of section 1 are the last.

**Pictures** (in the folder named at the top):
- `cmp_side.png`: the owner's picture, our Unreal still's side-on animal at 1:1, the reference, the sheet model.
- `cmp_below.png`, `cmp_edge_a.png`, `cmp_edge_b.png`: the same from below and edge-on, with "columns only" in place of the owner's picture.
- `terms_a.png`: columns only; then each term alone: slab, lamp shadow, glow. `terms_b.png`: all three; all with the gel off; the reference; all with a lens's veil.
- `round2_dense_arms/`: the same sheets from the second round, arms 0.26 to 1.7 deep, the bell milkier, and the shadow still sharp.

**How close the cheap model is to the reference** (light 0 to about 1, both blurred 2 pixels to the reference's softness, over lit pixels):

| view | mean light: reference, sheet model, columns only | RMS difference, sheet model | columns only |
|---|---|---|---|
| side | 0.300, 0.321, 0.373 | 0.070 | 0.113 |
| below | 0.253, 0.269, 0.303 | 0.057 | 0.089 |
| edge-on | 0.312, 0.331, 0.391 | 0.061 | 0.122 |

**What I saw, each term alone** (side view):
- **Columns only:** the arms are flat cut-outs, evenly lit from root to tip, though they are whole ribbons with a midrib and frills. This is our still's "paper strips", reproduced with a different animal: so it is the light and not only the mesh.
- **Slab:** with dense arms (round 2) the folds get a lit and a turned-away side and the ribbons become objects; the gonads get a lit edge. With thin arms (last round) the change on the arms is slight, as the table says it must be, and stays on the midribs and hems.
- **Lamp shadow:** the arms' upper third under the bell is dimmer, and the hollow side of the edge-on bell darker than its crown side. This is the one term that says where the lamp is. Sharp, it drew a hard line on the arms (round 2).
- **Glow:** a soft warm light round each gonad inside the gel, and milkier hems. My first constant was twice too strong against the reference (a smudge); halved.
- **Gel off:** a glass shell, with a dark clear gap between skin and inner bowl. That is nearer the owner's picture than any milky setting.
- **Order** (reference against sheet model): in the reference the near arm hides the far one; in the sheet model they average and look a little more see-through. No other difference I could point to.

**Beside the owner's picture and our still, honestly.**
- Against our still: the bell has a limb that falls inward and a visible body between two skins, where the still has one even veil; the arms have soft tone across them, where the still has a flat grey with a drawn hem; the gonads sit in the gel.
- Against the owner's picture: mine is still plainly computer-drawn. Its bell is a cyan fog where his is clear with crisp dense parts; its arms are broad tongues (my test animal's form is crude: form is not this note's subject); everything is equally sharp; and every canal and hair is alike.
- His picture has lit water behind the animal. Part of why it reads as glass is that the bell dims and shifts the water seen through it. On black water that cue does not exist, whatever we do to the light.
- The softer picture of the two, the reference (its cells are 1.3 pixels), looks the more real. That softness is the lens's, not the gel's.
- Nothing moving was drawn. Nobody else has looked at these pictures.

## 4 Fitting it to our drawing, and what it costs

Today: one additive, unlit, two-sided material, after the depth-of-field pass, negative values allowed, no sorting; the grade is a post material before the bloom that reads the finished picture (`aq_jellies.py:149-150, 199-200`) **[read]**. The P4000 holds 60 at 0.77 of 2,160 lines with little to spare; the 4060 has about 7.5 ms to spare at full 4K and under 1 GB of memory free (`look2-diagnosis.md` section 4).

### Step 1: the four terms on today's drawing (no engine feature)

| what must change | where | Unreal | cost |
|---|---|---|---|
| The three channels carry the three sums, not a colour | `jellies_light.hlsl`, its last two lines | Additive blending adds each channel by itself: `BF_One, BF_One` **[read]** (`TranslucentRendering.cpp:2706`). That the three sums reach the grade unmixed at a reduced picture size, in HDR, and with the in-frame smoothing: **[try]** (they should: the grade runs before the bloom and before the smoothing, on a 16-bit float picture, `r.SceneColorFormat 4`) | none |
| The one line, then the colours | `jellies_grade.hlsl`; it needs `Tint`, `Pale`, `Warm`, which the light shader has today | a post material may read a material parameter collection **[try]** (not looked up) | one exp and a division a pixel, once |
| The slab | `jellies_light.hlsl`, arms, ring, stomach; a profile for the gonads | none | three exp and about 20 operations a paint, only where the depth is over 0.05. My estimate: under 0.3 ms on the P4000 **[try]** |
| The bell's shade | `jellies_place.hlsl` (vertex): one quadratic and the wall's profile; one more number handed to the pixel shader | whether the material has a spare interpolated value: **[try]** (it passes 10 today besides the two UV sets) | next to the 30 point reads a vertex it is nothing **[try]** |
| The glow | `jellies_light.hlsl`, under sheet and gel | none | one exp a paint on the bell's sheets |
| A normal that means something | `JELLY::arm` already returns one; check that it includes the frills | none | none |
| The specks | `jellies_speck_light.hlsl`: light into `lit`, nothing into `depth` | none | none |

- No thickness pass: `depth` is the thickness, summed in the same pass. No second pass. No sorting. No new texture, so no memory on the 4060.
- Nothing the world sends changes, so the swimming is untouched. The contract (section 0) is not touched.
- The bell's shade uses the bell's shape at rest, scaled by how far it has closed (texel 5). Whether the shade swims on a beating or kinked bell: see it first in `jellies_shader_check`, then **[try]**.
- **Fallback for each:** every term is a factor on E; set it to 1 and that term is gone. If the post material cannot have the collection, keep one hue in the light shader and resolve only `k` in the grade.

### Step 2, only if near-hides-far is wanted: Unreal 5.9's order-independent translucency

What the source says **[read]** (`Renderer/Private/OIT/AVBOIT.md`, `OIT.cpp`, `AVBOITExtinctionPass.cpp`, `BasePassPixelShader.usf:2585-2645`, `AVBOITResolve.usf`):
- `r.OIT.Method`: 0 none, 1 "AVBOIT" (Drobot, SIGGRAPH 2025), 2 sorted pixels. The code's default is 0 (`OIT.cpp:59-66`); the engine's own note says 1: they disagree. For ordinary meshes it is off until `r.AVBOIT.NonNanite 1`.
- How it works: every translucent mesh is first drawn at an eighth of the size with a slim shader that gives only its opacity, into a volume of extinction (128 slices of depth, packed where the meshes are). Then each is drawn at full size in any order, its light weighted by the transmittance in front of it, into three additive targets; a last pass resolves `C = Accum * (1 - T) / Norm + behind * T`.
- The small draw runs the material's own vertex shader with its position offset, so sheets placed from the points texture are followed.
- **Additive materials take no part in the volume:** "Additive events never attenuate; they only carry weighted color". Ours would have to become "alpha composite": light out = E x (1 - exp(-t)) x colour, opacity = 1 - exp(-t).
- Its targets are `R11G11B10`: no negative values. The gel by signed distances goes; the closed-form chord (`Gel.w = 0`) stays.
- Its stated limits: order inside one slice is lost (then it is step 1's averaging); weights are taken at the volume's resolution, so where a near part crosses a far one the mix steps at 8 pixels; a material must give its own light only.
- Memory, from its table scaled to our sizes: three targets of 4 bytes a pixel, the volume's table (an eighth of the picture each way x 128 x 4 bytes) and the packed extinction: about 185 MB at 3,840 x 2,160, about 110 MB at the P4000's 2,957 x 1,663 (arithmetic).
- The project is already D3D12 with SM6 (`unreal/Config/DefaultEngine.ini:26-29`), which it wants.

Cost on the P4000 at 4K: **[try]**, nothing measured. What it adds: every animal's vertices a second time (about 30 point reads a vertex); three writes of 4 bytes where there is one of 8, at some 20 paints a lit pixel; one read of the volume a paint; one full-screen pass. My guess is 1.5 to 3 ms, which the P4000 would pay for in sharpness. On the 4060 the memory is the question: it breaks "must not grow" and needs the lead's yes.
Depth: 128 slices over a tank 1.2 m deep is about 1 cm a slice at best. The bell's two walls (2 to 3 cm of gel) are told apart; the folds of one arm are not.
**Fallback:** step 1. It is the same material with uniform weights, so nothing is thrown away.

### Looked at and set aside

| what | why not | mark |
|---|---|---|
| Sorted pixels (`r.OIT.SortedPixels`, method 2) | a project setting, needs raster-ordered views, keeps 4 samples a pixel (`MaxSampleCount` 4) against our 20 paints; its per-pixel lists at 4K would be several hundred MB | **[read]** the settings; the memory is my arithmetic |
| Sorted triangles (`r.OIT.SortedTriangles`, on by default) | sorts an instance's triangles by where the mesh says they are; ours are placed in the vertex shader, and rest positions "only give bounds" | **[read]** the setting; that it sorts by rest position: **[try]** |
| Substrate (thin surfaces, slabs with a mean free path) | `r.Substrate` is 0, read-only, and not set in our project; switching it on rebuilds every material of every aquarium scene. Its slabs are for lit, closed surfaces in the engine's own lighting; ours is an unlit stack of open sheets with the lamp worked out in the world | **[read]** the setting; the rest is my reading |
| Lit translucency with the engine's own self-shadow ("Volumetric Translucent Shadow" on the mesh; Fourier opacity maps) | Epic: it suits "primitives with smoothly changing opacity like particles" and "has artifacts when used on highly opaque surfaces"; the per-object shadow needs fixed, correct bounds. It would mean a real light, lit shading at 20 paints a pixel, and a shadow pass an animal. Section 2.3 gets the same shade from one quadratic | **[read]** (`PrimitiveComponent.h:579-585`; Epic's "Lit Translucency" page, as a search extract) |
| Single layer water; thin translucent | one surface with the scene refracted behind it; a tinted pane. There is nothing behind to bend or tint, and the animal does not bend light | **[read]** their names in the shader folder only; my reading |
| Refraction, a glint of the lamp bar | not there in the animal (section 1) | physics, not Unreal |
| The additive target's alpha as a free fourth sum | additive blending writes alpha as `Zero, InverseSourceAlpha`: it multiplies, it does not add. A product of (1 - opacity) would be the transmittance itself, but whether a post material sees the after-depth-of-field target's alpha is not known | **[read]** the blend; **[try]** the rest. Not needed: three channels are enough |

## 5 The first three Unreal experiments, before committing

1. **The three sums, with every E at 1.** `jellies_light` returns (depth less the gonads', depth, the gonads' depth) in place of its colour; the grade resolves. One still on the build session's level: it must match today's still where the tissue is thin, and be a little dimmer and more coloured where it piles up. Then the same at the P4000's 0.77 size and through the HDR pass, and frame time before and after. This proves the carrier and costs nothing if it fails.
2. **The slab and the shade, moving.** Both on, a 120-frame clip of one beating animal close to the glass and one far off. Look for: shimmer where folds are finer than a pixel (the slab follows the normal; the column did not); the shade swimming or popping on a bell that kinks; the ring's shadow as a line. Draw the same clip first with `jellies_shader_check` on the processor (`JELLIES_SHADERS=<folder>`).
3. **The engine's order-independent method on a copy of the material** ("alpha composite", closed-form gel): `r.OIT.Method 1`, `r.AVBOIT.NonNanite 1`. Does the small draw put our vertex-placed sheets in the right slices (`r.AVBOIT.Visualize 2` and `5`, `r.AVBOIT.DumpGather`)? Does it work after the depth-of-field pass with our grade? Frame time and card memory before and after, on the P4000 only. Decide on step 2 from this and from whether step 1's averaging shows in experiment 2's clip.

## 6 Not done, not known

- Nothing was run in Unreal; no frame time or memory figure here is measured.
- One animal, still, three views. No two animals overlapping, nothing moving, no bell pressed on the glass, no contracted bell.
- The optical depths are fitted by eye to one picture. No measured scattering of a moon jelly's tissue was found (the anatomy note's section 7).
- The glow's two constants are fitted to my own reference, whose second scattering is a blur, not a solution.
- The phase function of jelly tissue: not known; left out.
- The slides of the engine's method could not be read here (no PDF tool on this side), so its published cost is not quoted.
- Whether `jellies_shader_check` applies the grade, so that the three sums can be seen there end to end: not checked.
- What the other studies of this round found about form, focus and sameness: not read.

## Sources

- Unreal 5.9 source, read today: `Engine/Source/Runtime/Renderer/Private/OIT/AVBOIT.md`, `OIT/OIT.cpp`, `OIT/AVBOITExtinctionPass.cpp`, `TranslucentRendering.cpp` (blend states, about line 2690 to 2745), `Engine/Shaders/Private/BasePassPixelShader.usf`, `AVBOIT/AVBOITResolve.usf`, `AVBOIT/AVBOITExtinctionPass.usf`, `RenderCore/Private/RenderUtils.cpp:2238` (`r.Substrate`), `Engine/Classes/Components/PrimitiveComponent.h:579-585`, `Engine/Public/MaterialSceneTextureId.h`.
- Drobot, "Adaptive Voxel-Based Order-Independent Transparency", Advances in Real-Time Rendering, SIGGRAPH 2025: research.activision.com/publications/2026/adaptive-voxel-based-order-independent-transparency (the page; slides not readable here).
- Epic, "Lit Translucency": dev.epicgames.com/documentation/unreal-engine/lit-translucency-in-unreal-engine (search extract).
- Index of refraction and water content: ncbi.nlm.nih.gov/pmc/articles/PMC12406395 (1.344 on *Physalia*), frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2024.1428976 (search extracts).
- From memory, not opened today: Chandrasekhar, *Radiative Transfer* (1950); Hanrahan and Krueger 1993; McGuire and Bavoil, "Weighted Blended Order-Independent Transparency", JCGT 2013; Jansen and Bavoil, "Fourier Opacity Mapping", 2010.
- This project's notes of today: `research_notes/Aquarium views/jellies-render-prior-art.md`, `jellies-anatomy-look.md`; `look2-diagnosis.md`.

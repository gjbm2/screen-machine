# Drawing a convincing jellyfish: what others already do

1 Jan 2027. For the owner's ask of 1 Jan ("compare this image with the version we are rendering. needs a LOT of work"; "there must be good prior art for this too we can learn from").
**V** = I opened it and read the code, page or picture. **R** = reported second hand, or from memory of a source that would not open. **G** = my reading or design choice.
Adds to `jellies-mesh-prior-art.md` (meshes, parts lists, the arm formula) and `jellies-glow-reference.md` (the exhibit, colours, the beat). Nothing downloaded is in the repo; code quoted here is a few lines each, with its licence.

## 1 Conclusions

1. **Nobody has published the whole animal of the owner's picture in real time.** The open work splits into three ways of drawing the bell (§3a). The best of each part is spread over six code bases and two old Stanford projects. No source draws hundreds of rim hairs or truly frilled arms in real time (§6).
2. **The bell: sum optical depth, then map once.** Every sheet adds "how much gel the line of sight crosses" times its colour; one curve at the end, `1 - exp(-sum)`, turns that into light. This is a 2003 NVIDIA method and the textbook model for a glowing volume, and Pelagic (the closest look to ours) moved to it after giving up stacked additive shells (V). It cannot burn out, needs no sorting, and our grade already holds the curve.
3. **The bright silhouette needs no special rim term.** A shell 0.13 of the radius thick is 3.8 times longer to look through at its edge than at its middle (arithmetic). The owner's picture measures about 4 to 1 (V, §2). Path length = thickness / facing, with facing held above about 0.24, is all Pelagic uses (V).
4. **Pale, then white, comes from the same curve.** Applied to each colour, a cool tint is bluish where the gel is thin and near white where it is thick. Our lamp colour (0.04, 0.15, 1.0) is too pure for that: the picture's body is about (0.22, 0.70, 1.0) where thin (V, §2).
5. **Peach gonads need a second colour term.** Stanford's 2004 project found the look of these animals under UV is fluorescence, and drew it as light given off inside a thin layer, its strength painted per part (V). So: scatter takes the lamp's colour, each glowing part has its own colour and takes only the lamp's strength.
6. **Crisp loops and fine lines are a filtering problem with a known answer:** exact distance to an arc for the horseshoes, band-limited lines or a small mip-mapped polar picture for the canals (§3b).
7. **The fringe as hair is the wrong tool at this size.** The general answer for many sub-pixel lines is to stop drawing them as geometry: a sheet that carries the lines as a filtered pattern (fins, hair cards), with the one-pixel clamp we already have for the few real threads (§3c).
8. **Frills are extra edge length, in two or three sizes at once, fixed to the arm and carried by a simulated spine.** Five sources agree on that (§3d). The folds show because a sheet seen edge-on adds up, so the arm must be a real, finely cut ribbon, not streamers.

## 2 The owner's picture, measured (V; look, never copy)

`C:\Users\Greg\sm-aquarium\review\jelly-target.png`, 554 x 554, white-lit on teal, grading unknown: trust ratios. Linear values, Y = luminance, "depth" = -ln(1 - Y), the sum that `1 - exp(-sum)` would need.

| Where | Linear RGB | Y | Depth |
|---|---|---|---|
| Water, dark part | (.001, .02, .05) | .02 | - |
| Bell, thin upper left | (.07, .23, .35) | .20 | 0.2 |
| Bell, middle (arms and organs behind) | about (.5 to .7, .6 to .7, .75) | .33 to .7 | 0.4 to 1.2 |
| Silhouette at the crown, one to two pixels | about (.72, .72, .78) | .71 | 1.2 |
| Just inside it, over 6 % of the bell's width | | .55 falling to .33 | 0.8 to 0.4 |
| Gonads | (.87, .69, .63) | .73 | 1.3 (red 2.0) |
| Brightest 0.1 % of the picture | | .94 | 2.7 |

- So the whole animal sits between depth 0.2 and 3, edge to thin interior about 4 to 1, and almost nothing reaches 1.0.
- Ours (`jellies_black27/0000.png`, V, linear): lit pixels that are not white have a median red/blue of 0.06 and green/blue of 0.18, against the picture's 0.2 and 0.7 where thin and 0.9 and 0.9 where thick; 3 % of lit pixels are pure white. The bell is one even fill with no fall from edge to middle.
- The picture's rim hairs stand about 5 px apart on a 340 px bell: of the order of 200 round the whole rim (G, counted on the near side). The canals are about as many.

## 3 What each source does, by part

### 3a The bell: clear gel, bright silhouette, no burn-out

Three families (V, all read in code unless marked):

| Family | Who | What it is | For us |
|---|---|---|---|
| **Rim light** | Rodić's jellyfish (MIT), particulate-medusae (Artistic 2.0), rand-monster (MIT), Luminescence (CC BY-NC-SA), the Unreal forum and ArtStation pieces (R) | Brightness or opacity = a power of (1 - facing), over a painted or flat body. Normal alpha blending, sorted | An outline, no sense of a thick clear body. Layers that overlap simply add |
| **Optical depth** | Pelagic's `JellyTissue.js` (MIT), NVIDIA "thick volumes" 2003, Stanford 2004 | Light = 1 - exp(-k x path), path = thickness / facing | **Ours.** Saturates by itself |
| **Glass** | aurelia (MIT), Pelagic's first materials | Physically based transmission: the scene behind is refracted and blurred; Unreal's Thin Translucent is the same idea | Needs something behind to bend. In black water it shows nothing. Needs sorting |

**Pelagic, the lines that matter** (`src/scene/materials/JellyTissue.js`, MIT, © 2026 Mani Marami Milani; V):
```js
// "Optical depth combines a anatomical thickness profile and the viewing path."
const thickness = v.oneMinus().max(0).pow(1.4).mul(.30).add(.04).add(canals.mul(.20).mul(mesoglea)); // v: 0 crown .. 1 rim
const facing = normalView.dot(positionViewDirection).abs().max(.24);
const path = thickness.div(facing);
const absorption = path.mul(-1.7).exp().oneMinus();
material.colorNode = mix(vec3(.18,.39,.67), vec3(.60,.78,.89), absorption);   // thin: deep blue; thick: pale
```
- One sheet, no second wall, nothing is ever taken away. Thickest at the crown (0.34), 0.04 at the rim; canals thicken it a little, so they show as gel, not paint.
- Its own comment on why: "Recover the old blue/violet personality in the approved tissue, not in concentric additive shells." The additive rim, ribs and crown rings of its first version are switched off in the improved one (V, `LivingAppendages.js`).
- Cost: about ten operations a pixel. It blends by ordinary alpha and sorts; the formula does not depend on that.

**NVIDIA, "Rendering Objects as Thick Volumes"** (Greg James, ShaderX2 and the GDC 2003 Direct3D tutorial, nvidia.com/docs/IO/8230/D3DTutorial_EffectsNV.pdf; V, slides):
- "Sum the depths of all back faces. Sum the depths of all front faces. Difference of the sums is the total thickness." Then "Thickness * scale -> TexCoord.x", an "artistic or math color ramp": "very easy to control the look".
- Order does not matter, so no sorting. It asks for closed hulls, and for care where a hull meets the near plane or a solid: a front face without its back face gives a wrong or negative thickness.
- **That is our `Gel.w = 1` path exactly** (each sheet adds or takes away its distance), and those are its known faults: open sheets, a sheet cut at the glass, a fold hiding one wall. Our dark holes are of this kind (G). Pelagic's one-sheet profile cannot go negative.

**Why summing depth and mapping once cannot burn out.** For a medium that glows evenly and hides itself, light = colour x (1 - exp(-depth)) (N. Max, "Optical Models for Direct Volume Rendering", IEEE TVCG 1995; R, from memory: the PDF did not answer). Mapping the sum is the same as "screen" blending every layer, 1 - (1 - a)(1 - b)..., which gives the same result in any order and never passes 1 (arithmetic).
- `jellies_grade.hlsl` already has `1.0 - exp(-1.25 * v)`. So what `jellies_light.hlsl` returns is already a depth; it only has to be in the range of §2 (0.2 to 3 before the 1.25), and the `clamp(I, -2.0, 4.0)` and the pull to white above 0.55 stop being needed (G).
- Keeping hue where it is bright: rand-monster maps luminance and scales the colour by the result, "per-channel ... rotates saturated cyan -> green; scalar-luminance keeps our palette" (`src/render/post.ts`, MIT; V). Per colour goes to white as it thickens; by luminance keeps peach peach. Use per colour for the gel, and hold the gonads under the point where they whiten (G).

**A crisp margin on top of the soft edge.** particulate-medusae's gel (`static/glsl/shaders/gel-frag.glsl`, Artistic 2.0, © Ash Weeks; V) is two steps, a broad one and a narrow one:
```glsl
float rim = 1.0 - max(dot(eye, normal), 0.0);
float rimLight = 0.25 + smoothstep(0.25, 1.0, rim) * 0.5 + smoothstep(0.90, 1.0, rim) * 0.8;
```
The second step, the last tenth of the turn, is the bright line at the silhouette in the owner's picture. With path = thickness / facing it comes free if the floor on facing is low enough on the outer skin only (0.12 rather than 0.24 gives 8 to 1), and is one pixel wide at least (G).

**Reading the dome as a surface.** Every glassy bell that reads as a dome also has one soft highlight from above: Pelagic "analytically filtered, broad water-light lobe", `pow(max(dot(dir, key), 0), 18 .. 2)` times (.48, .61, .65); rand-monster `pow(.., 30) * 0.6`; Luminescence `fresnel * reflection * up-facing` (V). In water a real bell hardly reflects (G: its index is almost the water's), so keep it faint: it is there to show the curve, and the owner's picture has one, upper left.

### 3b Gonads and canals

| Way | Who | Note |
|---|---|---|
| Painted or generated picture in (angle, radius), mip-mapped | Pelagic `BioluminescenceMap.js`: 512 x 256, R mottling, G canals, B cells, built in code (V). Rodić: hand-painted (V). The Sketchfab moon jelly: one picture (mesh note) | The graphics card filters it. Our contract already names `T_JellyMoonDrawing` (R canals, G horseshoes, B streaks) and the shader does not use it |
| Formula in the shader | aurelia: 16 lines from the angle, wobbled by noise, faded in at 0.2 and out at 0.85 of the radius (V). Luminescence: `sin^8` lines and a ring as a band between two smoothsteps (V). rand-monster: `pow(abs(sin(2 angle)), 5)` blobs (V) | Sharp close up; must be filtered by hand far away |
| Geometry | Pelagic: four flattened spheres, additive, warm (V). Houdini course and siwel-cg: veins by "Find Shortest Path" from points near the crown to points at the edge, swept into tubes (V, text) | Real depth. Too heavy for canals; fine for four gonads |

- **Crisp horseshoes: the exact distance to an arc.** Inigo Quilez, iquilezles.org/articles/distfunctions2d (V; the page states no licence, so take the maths, not the text):
  `sdArc(p, sc, ra, rb) = ((sc.y*p.x > sc.x*p.y) ? length(p - sc*ra) : abs(length(p) - ra)) - rb`, with p mirrored in x, sc = (sin, cos) of the half opening, ra the loop's radius, rb half its width. `sdHorseshoe` on the same page gives square-ended arms.
  Then brightness from the distance with an edge one pixel soft (`fwidth`), not a Gaussian: ours is `exp(-R0*R0/(thick*thick))`, which is why the rings are blurred (G). In the picture each gonad is a tube, brighter at its two edges than along its middle: the shell rule of §1.3 again, across the tube's width (G).
- **Fine lines that never shimmer: band-limit them.** Inigo Quilez, iquilezles.org/articles/bandlimiting (V; no licence stated; one line of maths):
  `fcos(x) = cos(x) * sin(0.5*w) / (0.5*w)`, `w = fwidth(x)`; cheaper, `cos(x) * smoothstep(6.2831, 0.0, w)`. A line pattern built from `fcos` fades to its own average exactly as the lines close to a pixel apart. `jellies_shader_check` knows `fwidth`, so it can run there.
- **Canals that look grown, not ruled:** the Houdini recipe (github.com/CIS-566-Fall-2023/hw02-jellyfish; V): remesh the bell into triangles ("otherwise you'll end up with very square looking veins"), shortest paths from start points to end points, then resample, fuse, smooth. Done once in Python on a jittered disc and baked into the drawing's R channel, it costs nothing at run time (G).
- **Depth inside the gel:** Luminescence samples its inner drawing on 8 nested shells along the view and averages (`VolTex`, `VOLUME_STEPS 8`, shells at radius .8 + i x .015; V). We get the main part of that free, because our drawing is on its own under sheet. Two or three extra samples shifted along the view would give the gonads body (G).

### 3c The rim fringe

What the open real-time work has (V): aurelia 20 tentacles as six-sided tubes; Pelagic tubes plus additive four-sided "filaments"; particulate-medusae 108 GL lines; Luminescence 13 cones; the Unreal pieces a few Niagara ribbons with curl noise (R). **None draws a fringe of hundreds.** Offline work uses a hair system with guide curves (the Houdini course's hair video, Blender's particle hair; R) and the renderer's own hair filtering.

The general prior art for many lines thinner than a pixel:
- **Never thinner than a pixel; dim instead.** Emil Persson, "Phone-wire AA" (Avalanche Studios, SIGGRAPH 2012 course and GPU Pro; R, from memory: humus.name was behind a check): `radius = max(actual, pixel_radius); fade = actual / radius`. **We already do this** (`seen = max(wide, far_ * Px * 1.5)`, `gain *= wide / seen` in `jellies_place.hlsl`; V). It stops crawling of one line. It does not stop 1,300 lines from beating against the pixel grid when they lie one to two pixels apart.
- **Prefiltered lines.** Chan and Durand, GPU Gems 2 ch. 22 (V): brightness across a line is a table of the line convolved with the filter, looked up by distance; a fixed cost, about ten instructions. Our ribbon's profile (`1 - 16 v^2` plus a veil) is a hand-made version.
- **Carry the hairs on a sheet.** Fur "fins" (Lengyel and others, "Real-Time Fur over Arbitrary Surfaces", 2001; R) and game hair cards: a strip standing on the surface, its hairs a pattern on it, filtered as a picture. For us (G): one curtain hanging from the rim, placed by the same 32 strands of 11 points, with 200 to 400 hairs drawn by a band-limited comb (`fcos`, or a one-row mip-mapped picture of hairs of uneven length). Near, they are separate hairs; as they close to a pixel apart they become the even veil they should be, with nothing to shimmer. Far fewer triangles than 1,300 ribbons. Keep two or three dozen real ribbons for hairs that cross the silhouette. Seen from straight below, the curtain is edge-on and collapses onto the rim line, as real hairs seen end-on do.
- Cost: one sheet of about 64 x 11 quads an animal, one `fcos` and one noise a pixel. It fits additive drawing and the points we already send. **Not proved anywhere for a jellyfish: the parts are prior art, the combination is mine.**

### 3d The frilled arms, and how they move

| Source | How the frill is made | How it moves |
|---|---|---|
| **Pelagic** `anatomy/mantle.js`, `membraneSection` (MIT; V; formula in the mesh note) | "Accordion pleats, not a twisting flat sheet": width `(.055 + .32 sin(pi t)^.65)`, a fold across, a second along at `sin(30 t)` growing as edge^2, 17 columns across in the improved arm | "Central spine on the simulated centerline; flutter lives at the free edge." The fold's phase drifts slowly (`t*22 - phase*.42`). The four spines are kept apart: clearance `.10 + .82 sin(pi t)^.7`, three passes a step |
| **Stanford CS348b 2004**, Fatahalian and Foley, graphics.stanford.edu/courses/cs348b-competition/cs348b-04/jellies (V, page) | A long thin sheet on a spline. Two splines set the height of the two edges; in between, "quadratic in x". Their control points come from **a random walk, which looked better than noise**. The width is another random spline; the frames twist along the spine | A damped rope of springs for the spine; the edges are moved by a sine a little faster than the forces on the spine. "None of these effects have a physical basis" |
| **particulate-medusae** (Artistic 2.0; V, mesh note) | The free edge is 2.4 times as long as the inner edge, held by length limits, so it has to fold | Particles with minimum and maximum distances |
| **aurelia** `medusaOralArms.js` (MIT; V) | A cloth of 35 x 5 points. Every fifth row is tied to the row five above by a weak spring of **0.3 to 0.5 of its true length**, and the row spacing is random (1 to 1.5): the strip crumples along its length | Verlet cloth, spring strength 0.005 |
| Houdini: SideFX "Jellyfish Project", siwel-cg, the course (V, text) | Guide curves, then Sweep into strips, then a cloth solve | Vellum; the ruffle is whatever the cloth does |
| iRender's differential-growth figure (irendering.net/cinema-4d-differential-mesh-growth-scene-nodes; V) | "3% longer gives gentle waves, 38% longer gives tight ruffles" (rim of a disc against its circle) | Offline growth, not real time |

- The physics behind all of them: an edge longer than its root must buckle, and it does so in several sizes at once, each finer one closer to the edge (Sharon, Roman, Marder, Shin and Swinney, "Buckling cascades in free sheets", Nature 2002: successive waves about three times shorter; R, from memory, the paper is behind a login). So two or three ruffle lengths, each about a third of the last, each confined nearer the edge.
- **What makes the folds visible is the sheet, not a line drawn on it.** In the owner's picture the ribbon is faint face-on and bright wherever a fold turns edge-on. Additive light with 1 / facing does that by itself, provided the arm is one whole ribbon with true normals of the folded surface (rand-monster and aurelia both take two neighbours and cross them in the vertex shader; V) and enough columns to bend: Pelagic uses 17 across, ours has 10 near and tears the sheet into strips.
- Lengths: aurelia's arms are about 2.2 bell widths (35 rows of 0.10 to 0.15 on a bell of radius 1; V). The picture's are about 1.2 to 1.5 widths. Mayer gives one radius for the living animal (mesh note).
- None of these sources has arms as good as the picture. The picture's look (a midrib, two frilled lips, deep folds) is nearest to Stanford's description and Pelagic's formula together.

### 3e Colour and glow in the dark

- **Fluorescence as its own term.** Stanford 2004 (V): the "dominant appearance came from fluorescence under UV light"; drawn as even light given off inside the thin surface model (Hanrahan and Krueger's layered surface), "texture-mapped ... across the bell and tentacles". Stanford 2003 (graphics.stanford.edu/courses/cs348b-competition/cs348b-03/jellyfish; V): their best pictures used absorption only, the outer part taking red away so the inner parts showed.
- **Warm inside, cool outside** is nearly universal (V): Rodić, body light (0.6, 0.4, 0.1) plus (0.5, 0.2, 0.1), rim (0.2, 0.5, 0.6) x (1 - facing)^2; aurelia, orange (1, .5, .1) and red (1, .2, .1) pattern, arms (0.85, 0.85, 1.0); Pelagic, organs 0xe9c38a glowing 0xb66c2c, tissue (.18, .39, .67) to (.60, .78, .89); rand-monster, magenta gonads (1, .35, .8) "shining through the apex".
- **Colour by depth** (Pelagic's `mix` above, NVIDIA's ramp): thin gel deep, thick gel pale. With a per-colour `1 - exp`, a tint of about (0.25, 0.7, 1.0) gives it without a ramp (G, from §2).
- **Bloom:** Stanford added it afterwards; aurelia gives each part its own bloom strength; the owner's picture has none to speak of: its lines are crisp. Ours is 0.13: leave it or lower it (G).
- For us (G): `jellies_light.hlsl` returns `Tint.rgb * I`. It would return `Tint.rgb * I_scatter + Own.rgb * I_glow * lamp strength`, with `Own` a peach of about (1.0, 0.72, 0.6) for the gonads only, at a depth of about 1.3. The lamp's slow drift still moves the body; the gonads keep their hue, so it is steady and small and does not compete with the movement.

## 4 The sources, one by one

| Source | Licence | Read | Worth |
|---|---|---|---|
| **Pelagic**, github.com/Denoax/pelagic-jellyfish-webgl | MIT code | V: `JellyTissue.js`, `BioluminescenceMap.js`, `mantle.js`, materials of `LivingAppendages.js` | **Best.** Optical-depth tissue, mip-mapped drawing, pleat formula, spines kept apart |
| **Luminescence**, BigWings, shadertoy.com/view/4sXBRn; mirror github.com/libretro/glsl-shaders `procedural/bigwings-luminescence.glsl` | CC BY-NC-SA 3.0: ideas only | V, whole file (the mesh note could not open it) | Inner drawing on 8 nested shells; ring as a band; tentacle core glow `pow(1 - fresnel, 20)`. A ray-marched distance field: nothing else carries over |
| **particulate-medusae**, github.com/milcktoast/particulate-medusae | Artistic 2.0 | V: the six shaders | Two-step rim; sine-sum "bulb" and "tail" patterns |
| **aurelia**, github.com/holtsetio/aurelia | MIT | V: pattern, bell material, arms, tentacles | Short-spring crumple; 16 wobbled lines. Its look is glass with a view-ray "inner glow"; not ours |
| **rand-monster/jellyfish** | MIT | V: `bell.ts`, `post.ts`, `tentacles.ts` | Hue-keeping tone map; normals from neighbours; an iridescent rim we do not want |
| **Rodić**, github.com/arodic/jellyfish (and Chrysaora) | MIT | V: both shaders | Painted picture x warm light + cool rim. The 2012 baseline |
| **Stanford CS348b 2004 and 2003** | course pages | V, pages (no code there) | Fluorescence as emission; arms from random-walk edge splines |
| **NVIDIA thick volumes**, Greg James | slides | V | Our gel method, its colour ramp and its faults |
| **Inigo Quilez**, band-limiting and 2D distances | none stated | V | The two formulas of §3b |
| GPU Gems 2 ch. 22, prefiltered lines | book | V | Line profile from a table |
| Houdini: SideFX Jellyfish Project, CIS-566 homework, siwel-cg "Magical Jellyfish", Rookies 34409 | tutorials | V, text only | Shortest-path veins; sweep then cloth. Shading is "a camera falloff through gradients to colour, emission, opacity": the rim family |
| Unreal: forum thread 84845, realtimevfx 19032, ArtStation GvrAm3 | - | V, V, R | Two-sided translucency "catastrophic", dithering ugly in motion, no answer given; "emissive, translucent, panning noise, fresnel"; ribbons with curl noise. Nothing to take |
| Clemson thesis "Surfacing Jellyfish for Peanut Butter Jelly" (2015); core.ac.uk 268632765 | theses | R, abstracts only: the files refused | RenderMan, refraction and subsurface, Mari maps. Cartoon characters |

## 5 Take these

Ranked by how much of the owner's list each closes.

1. **Everything is optical depth; one map at the end.** Source: NVIDIA thick volumes; Max 1995; Pelagic; rand-monster's tone map.
   Fit: `jellies_light.hlsl` returns depth x colour in the range of §2 (thin bell 0.2, silhouette 1.2, gonads 1.3, rim line up to 2.5); `jellies_grade.hlsl` keeps `1 - exp`, loses the pull to white, and the shader loses `clamp(I, -2, 4)`. Closes: burnt to white, flat fill, lost dome.
2. **The bell's gel from one sheet: thickness(u) / max(facing, floor).** Source: Pelagic `JellyTissue.js`; particulate's second rim step.
   Fit: the `part == 0` branch, as the existing `Gel.w = 0` path already nearly is; floor about 0.24 for the gel and lower for the skin's own line; drop the sheet that takes light away, or keep it only where both walls are certain. Closes: dark holes and smears, bright silhouette, faint inside.
3. **A pale tint and colour by depth; a second, own-coloured term for what glows.** Source: Stanford 2004; Pelagic; Rodić and aurelia for warm inside, cool outside.
   Fit: body tint near (0.25, 0.7, 1.0) x the lamp's drift; `Own` peach for the gonads through a new vector of `MPC_Jellies`; returned as two terms. Closes: one cobalt hue. (The water stays black.)
4. **Horseshoes by exact arc distance with a one-pixel edge and a tube profile; canals as band-limited lines, or baked once by shortest paths into `T_JellyMoonDrawing` and read with mips.** Source: Inigo Quilez (two articles); Pelagic's generated map; the Houdini vein recipe.
   Fit: replaces the Gaussian ring and the three-nearest-canal loop in the `part == 1` branch; of the order of 100 to 200 lines at the rim, uneven, fading to their mean by `fwidth`. Closes: blurred rings, smeared streaks.
5. **The fringe as a curtain that carries its hairs, plus a few real threads.** Source: fins and hair cards (Lengyel 2001); band-limited pattern (Quilez); one-pixel clamp (Persson), which we have.
   Fit: a new strip in `SM_JellyMoon` between the 32 strands (same points, same `j.skirt`), 200 to 400 hairs of uneven length by a comb in the pixel shader; the 1,300 ribbons drop to a few dozen. Closes: no fringe that reads, fat streaks. Unproven: try it on the processor check first.
6. **Arms as whole ribbons with frills from extra edge length in two or three sizes, fixed to the arm, on the simulated spine; let 1 / facing draw the folds.** Source: Pelagic `membraneSection`; particulate (2.4 x); Stanford (random-walk edges, twist); aurelia (crumple); Sharon 2002.
   Fit: `j.arm` and the `part == 3` branch: no tearing into strips; 16 or more columns across near; amplitude as (distance from the midrib)^2; normals from the displaced neighbours; a faint midrib line. Length and width are the world's (`jellies.py`): the second pass. Closes: smoky wisps, no ribbon, no frill, as far as 28 x 5 points allow.
7. **A faint, broad highlight on the outer skin from the lamp's side.** Source: Pelagic's water-light lobe; rand-monster; Luminescence.
   Fit: `Lit.z` is already the normal along the lamp; a soft power of it, at a depth of 0.1 to 0.2. Small, and the last to add.

## 6 Looked for and not found

- **A real-time jellyfish with a fringe of hundreds of hairs**, or one with arms as frilled as the picture. Not in any code or breakdown I opened.
- **A technical account of a shipped game's jellyfish:** Abzû (the GDC 2017 talk is a video: not watched; its write-ups say nothing on jellies), Subnautica, Sky. Nothing found.
- **A film breakdown with the method:** Pixar's *Finding Nemo* jellies ("transblurrency") appear only as a name; the retro-RenderMan article covers coral, not jellies. No fxguide or similar piece on jellyfish turned up.
- **A paper on rendering jellyfish or other clear animals in real time.** Found: the two Stanford course projects (offline), Rudolf and Mould 2009 (animation; the file was over the fetch limit, not read), Hirato (SIGGRAPH archive, animation), a Berkeley course project (no method given).
- **Unreal or Unity marketplace jellies with a write-up.** Listings only ("3 materials and 6 textures").
- **Anything on jellyfish in HDR, or on drawing them additively without sorting.** Our set-up appears to be our own; the nearest is the 2003 thick-volume method.
- **Would not open:** ArtStation (the "Dredge-inspired" Unreal jellyfish, the "Hubris squid shader"), humus.name (Phone-wire AA), Valve's wiki page "JellyFish", the Nature and Max papers, both theses' files, Shadertoy itself (read through a mirror). Where I cite these it is marked R.
- **Not checked:** whether a one-sheet gel is as good as the two-sheet one when a bell folds hard; the curtain fringe; any of this in Unreal.

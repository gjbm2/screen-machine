# Jellies, the third look: the build plan

1 Jan 2027, evening. A plan, for builders who work one after another on the one shared Unreal session. No file of the scene was changed, no Unreal job queued, nothing committed.
The owner on the first pass (3c719c266, live since 17:52): "still doesn't look very realistic -- too synthetic ... MUCH more sophistication is required here".
Built on four studies of today, which a builder reads before his stage: `look3-tells.md` (what the numbers say), `look3-gel.md` (light in gel), `look3-camera.md` (lens and water), `look3-form.md` (shapes), all in this folder; and on `look3-keeper.md`, `look2-diagnosis.md`, `../../jellies.md`.
`WORKING_ON_PC22.md` binds every stage: jobs through the queue on the P4000, never the 4060; never publish (hand the lead the names); the live files of `look2-diagnosis.md` section 5 are not edited in place.

**V** = I looked at it or measured it today. **R** = reckoned by a study, not measured. **[try]** = nobody has run it in Unreal.
Pictures of mine and the measuring scripts: `C:\Users\Greg\sm-aquarium\renders\check_jellies_look3_plan\` (outside the repo; `layers_deep_beside_target.png` holds the owner's picture, so none of it goes in).

## 0 What the picture must become

1. Not an X-ray. Each animal is a body lit by one lamp: thin and dim parts in the lamp's hue, dense and bright parts pale, a dark floor where it fades into the water.
2. A tank with depth. The nearest animals lead, crisp and bright; the far ones are dimmer and softer, together; the water stays exactly black.
3. A bell of glass with things inside it: a bright line at the silhouette, a clear band behind it, then the inner bowl, with gonads that lie in the gel and shift as it tilts.
4. Arms that are folded, gathered cloth: a broad smooth blade, a sheer lip, a bright crimped hem in rounded ruffles, none alike. Not a zigzag strip.
5. No two animals alike, and nothing that moves by a clock: every difference comes from the animal's own number and from the world's points.

**The four changes that carry most of it**, in the order they are built:

| # | change | whose finding | what it buys (V: by eye, on stills) |
|---|---|---|---|
| A | **One resolve, colour by density.** The sheets add three sums (lit depth, depth, warm depth); the grade turns them into light once and picks the colour from how dense the pile is. Lamp and water in full, acting on light | tells 1, 3, 4; gel's carrier; camera 4a | The largest single step. The X-ray goes at once (`tells_fakes/pair_5_colour.png`, my `layers_deep_crop0.png`) |
| B | **Arms as folded blades with gathered lips** (a meander, in closed form), shaded as bodies | form 1, 2; gel's slab | The largest step on the near animal, which is what the owner looks at (`check_jellies_look3_form/arms_pair_zoom.png`) |
| C | **Distance: far animals soft**, by a small gather in the grade from the depth the animals already write; a tight halo | camera 1, 3, 4; tells 2, 5 | The frame gets a front and a back (`check_jellies_look3_camera/sheet_deep_whole.png`) |
| D | **The bell as a glass body**, with its own shade, gonads in the gel between the arms, and each animal's own numbers | gel 2.3 to 2.5; form 3 to 5; tells 3, 7 | Not seen together yet: each half was drawn alone, on another animal |

**The plan's own picture (V).** I drew A and C together on the scene's own twelve animals, from the camera study's layers (each animal alone, the scene's shaders, before the grade), unmixed into gel, tissue and gonad: `combine.py`, `layers_deep_whole.png`, three crops, `layers_deep_beside_target.png`.
- Measured as the tells study measures: middle saturation 0.15 now, 0.45 with the second tuning; dim third against bright tenth 0.18 and 0.11 now, 0.52 and 0.21 after; lit codes unchanged (10th, 50th, 90th: 79, 126, 189); water more than 120 px from anything lit still 0.
- What I saw: the frame reads as a tank under one blue lamp, two animals lead, four are soft ghosts. Arms, fringe and far bodies take the hue; rims, hems and gonads stay pale.
- My first tuning was wrong: too much exposure made every near bell a flat pale disc (saturation 0.31). Less exposure and a slower paling fixed it.
- Beside the owner's picture the near animal is **still a drawing**: an even pale dome with no line and clear band, zigzag strips, drawn C rings. A and C do nothing for those. That is B and D, and it is most of what "synthetic" means close up.
- Not in it: the three sums across animals (animals were combined as the camera study did), the slab, the shade, any change of form, anything moving, HDR.

## 1 Where the studies disagree, decided

| question | the two sides | decision | why |
|---|---|---|---|
| The bell's light | tells: two real forms, a milky climb over 14 to 19 % of the width, or the target's line and fall. gel: one dial from glass to milk | **The target's: glass.** A line 1.6 to 2.2 times the plateau, falling to 0.4 within 5 to 8 % of the bell's width | It is the owner's picture. The climb belongs to white side light; both black-light references (r01, the film) have none. Gel's "all, gel off" was the nearest of its pictures. The gel's density still differs a little by animal (0.85 to 1.15) |
| Softening far animals | tells: widen and dim lines in the shader, no pass. camera: tried exactly that; beyond 2 px outlines stay hard and rings flood | **camera's gather in the grade.** `soft_` in the shaders stays at 2 px or less | camera drew it with the scene's shaders; tells' was a reading, not a trial |
| How soft | tells: photographs differ 7 to 10 times. camera: more blur makes a life-size scene read as a model | **camera's strength B**: sharp to 0.45 m, at most 15 px at the back wall in 4K | "High resolution" is the owner's. Start at 0.6 m if more than a third of the animals are soft |
| The halo | tells: photographs carry a long tail. camera: short, and the target has none | **Tight: 3 % of the light within 12 px, nothing beyond 30 px** | The black-water ruling. The TV and the viewer's eye add their own |
| Where lamp and distance dimming go | gel: into the light that reaches a part (E). camera: a formula that turns dimmed light back into depth | **Into E** (the lit sum), depth untouched | Exact for piles inside one animal, which are common. My arithmetic (V): where a dim animal's line crosses a bright animal's dense part, that part reads 14 % low (a third low at worst, dense on dense); the other way every pile inside a far animal is a third too bright, which is the wire look again |
| A widened line | camera 4b | **camera's formula there**, as a share of the pixel: `t = -ln(1 - share x (1 - exp(-t0)))` | A share of a pixel is geometry, so it belongs in depth |
| The gel's own light | gel: the gel takes the shade too | **The gel keeps the animal's middle light**, as now; slab and shade act on tissue and gonads | The signed gel sums need one weight an animal, or black holes come back (`jellies.md`, 27 Dec). At the glass end the gel's shade is a few per cent |
| Regular canals and gonads | tells: not a tell by the numbers; do not spend effort. form: 23 numbers an animal | **Do the ones the eye sees**: gonad shape, lobes, dent, oval, curl, fringe clumps, arm fullness. Canals that join a neighbour last, if at all | tells' own eye says the drawn C is a tell though its areas are not |
| A highlight on the skin (prior art, Take 7) | gel: the animal's index is the water's; there is no glint | **None** | Direction comes from the slab and the bell's shade |
| Near hides far (Unreal's order-independent method) | gel: a second step; 185 MB at 4K | **Parked** (section 6) | Order was the smallest difference on one animal; C untangles groups; the 4060's memory must not grow |
| Gonads' colour | tells: real ones take the lamp's hue. The target: peach | **Peach, held modest**, through the warm sum. No hue variety between animals | The owner's picture; colour must not distract |

**Joined, because they want the same engine feature:**
- **The grade material** carries A's resolve, A's colour and C's gather. Built in that order, each tap of the gather resolves its own sums and the taps are averaged as light.
- **One more value from vertex to pixel** is wanted twice in D (the bell's shade; dimming the far wall's drawing, which the first builder also found). Stage 0 finds out whether the material has one.
- **What a post material can read** is wanted twice: the lamp's colour (A) and the scene's depth (C). Both are stage 0.

## 2 What it may cost, and the line

- **The line: the north view on the P4000, as the service opens it** (3840 x 2160, 0.77 of the lines, HDR). Now 13.3 to 13.7 ms (`jellies.md`, "Cost"). A frame is 16.7. **Every stage ends at 15.5 ms or less, 60 a second with 0 or 1 gaps, still at 0.77.** Timed the first builder's way: `private_engine` through the queue, old and new alternated, 20 s each after 30 s, three pairs. No claim without the alternating runs.
  - **1 Jan, 19:51, after stage 0:** today's look 13.5 to 13.9 ms; stage 0 (the velocity pass off, three numbers) **12.3 to 12.4 ms**, 60 a second, 0 gaps, 1,025 MB, three alternated pairs. The line stays 15.5: 3.1 ms of room now, not 2. A stage that needs the scene's depth pays 1.4 ms of it back first (stage 3).
  - **1 Jan, 21:58, after stage 1:** stage 0 12.2 to 12.3 ms; stage 1 (the resolve in the grade, the day and a ceiling in the vertex shader) **12.2 to 12.5 ms**, 0.15 ms more in the mean of five alternated pairs, 60 a second, 1,025 MB. Room about 3.0 ms.
  - **2 Jan, 00:04, after stage 4:** stage 1 12.33 to 12.39 ms; stage 4 (the glass bell) **13.34 to 13.51 ms**, three alternated pairs, 60 a second, 0 gaps, 1,025 MB. **Room 2.0 ms.** Stage 4 took 1.1 ms, not the 0.3 allowed, and all of it in the vertex shader. **Two things every later stage must reckon with:** (1) a value carried from vertex to pixel in a place of its own (`g.vertex(move, "...")`, a new output of the vertex node) costs about 2.5 ms, whatever it holds: measured with the same two numbers as a new value (15.0 to 15.2 ms) and riding in the fourth place of `Lit` and `Nrm` (12.7 to 13.1). Stage 0's "two spare floats exist" is true and each costs a sixth of a frame. `Lit` and `Nrm` are now four wide and full; `Tell` was full before. So there is NO free place left: a later stage that needs another number at the pixel must free one or pay 2.5 ms. (2) Work in the vertex shader is dear on this card: a bowl fitted to twelve points of the bell and two rays against it cost 4.5 ms. [try, not tried: the engine seems to work the whole vertex out once for the position and once more for each carried value, three now. If that is so, carrying fewer values gives milliseconds back. It would pay for stages 2 and 3.] Runs: `check_jellies_r4/scripts/cost*.txt`.
  - **2 Jan, 01:35, after stage 2:** stage 4 13.28 to 13.41 ms; stage 2 (the arms, and the vertex kept) **9.78 to 10.01 ms**, five alternated pairs, 60 a second, 1,024 MB. **Room 5.5 ms.** The engine called `jellies_place.hlsl` once for each of the four numbers of each carried value (thirteen times a vertex with three values and the place): it now keeps its answer in statics keyed on `Old`, which gave about 4.5 ms back with the same picture. So stage 4's 2.5 ms for a new carried value no longer holds: a fourth value should now cost its own arithmetic only (not measured). The arms cost 0.6 to 0.7 ms.
  - **The HDR pass opens a pixel by its brightest colour, not by its luminance** (`SMHdr.usf`: from 0.6 of full, 1.28 times at 0.8, 1.9 at 0.9, 3.2 at 1). A blue body's blue is far ahead of its luminance, so "bodies under the knee" means: the brightest colour of a body under about 0.7 (code 215). Reckon it from any still with `check_jellies_r1/scripts/hx.py` (its 99th hundredth and its share over 200 nits come within a tenth of the engine's recording; its peak reads a sixth low); a reckoning by luminance is wrong by half, and cost me a build.
- **The 4060 cannot be timed by a builder** (no jobs on it). Hand the lead one line with every publish: the south view's rate and the card's memory before and after. No stage adds a texture; only stage 6 adds mesh memory (1 to 2 MB).
- **The studies' costs do not all fit (R):** resolve about nothing; slab, shade and glow under 0.3 ms; arms 1 to 2 ms; gather 1 to 2.5 ms; meshes some overdraw. That is 2.5 to 5 ms against the 2 between today's time and the line. So each stage is timed before the next starts, and room is looked for in stage 0.
- **If the line breaks,** in this order: fewer taps in the gather (8); second lips only on the nearest level; the finest arm shading only within 0.45 m; the gather off, halo kept. Never a step down in north's sharpness to pay for an effect.

## 3 The stages

Each ends with the tree and the build project matching, a still and a clip looked at, a timing, and a paragraph in `jellies.md` that says what was seen. Each leaves the scene fit to publish; the keeper decides and the lead publishes.

### Stage 0: the experiments that decide (one sitting; nothing goes live)

Shader drafts first on the processor (`JELLIES_SHADERS=<folder>` with `jellies_shader_check`), then in the tree for the Unreal jobs. End with the old text back unless an experiment is kept.

| # | try | a good result means | otherwise |
|---|---|---|---|
| 1 | **The carrier.** `jellies_light` returns (lit, depth, warm) with every light factor at 1; `jellies_grade` resolves with fixed colours; `grade()` in `aq_jellies.py` is given `Tint` from the collection. One still beside today's; again at `--percent 77`; one HDR shot from `private_engine` | Thin parts match today's within a few codes; the three values reach the grade unmixed, negatives kept: **road A**, the stages as written | The values are clamped or mixed, or a post material cannot read the collection: **road B**. Today's carrier stays (colour times depth, `1 - exp` a channel); stage 1 becomes `Pale` numbers and a colour each sheet picks from its own depth; slab and shade multiply each sheet's depth; dimming by camera's formula 4a. Less exact on piles; stages 2 to 7 unchanged |
| 2 | **The depth.** The scene depth shown as a picture by a post material at the grade's place, on the still's level. Then time the P4000 with the materials built with and without velocity (`--no-velocity`) | Animals and specks are in it: stage 3 builds the gather | Not in it: stage 3 ships the halo only and keeps `soft_` at 2 px. Either way, if the second pass costs over 0.5 ms and nothing uses it, build without it and bank the time |
| 3 | **Numbers only, no material build** (`jellies_still --steps level,still --vector ...`): (a) `Lamp=1.0,1.0,0.4,0` with `Depth=0.75,0.45,1.10,0.63`; (b) `Pale=0.8,0.35,0.06,0` with `Depth.w` raised until the nearest body sits where it does now; (c) `Gel=0.17,0.18,0.75,1` | Real Unreal stills of where A and D lead, within the hour. (a) is beside `check_jellies_look3_camera/01_dim_B_depth_domain.png`, (b) beside `tells_fakes/pair_5_colour.png`, (c) beside gel's `terms_b.png`, "all, gel off". If (a) and (b) beat today's still in the four crops, hand them to the keeper as a first publish | They are also road B's starting numbers |
| 4 | **The baseline and the spare value.** Time today's look (section 2). Compile `M_JellyMoon` with two more floats from vertex to pixel | The line for every later stage. A spare value: stage 4 as written | `DID NOT COMPILE`: pack the shade with the animal's number (`Tell.y` is the same all over one animal, in 1,000 steps: idea, [try]) |
| 5 | **Gonads 1/8 turn** (`jellies_light.hlsl`: the `four`, `a` lines, and the four canals "between the gonads") | On a face-on animal the arms hang between the rings, a cross: keep it for stage 1 | form read it from points and text, not from a still: if the arms already lie between, drop it |
| 6 | **Room.** One still and one timing with `--cvar r.AntiAliasingMethod=0` | The lines are already smoothed in the shader: if it looks the same, tell the lead (the setting is in `exhibits/jellies.yaml`, his live file) | Leave it |

Not in stage 0: Unreal's order-independent method (section 6).

**Stage 0, done (1 Jan, 18:40 to 19:55).** Stills `renders/unreal/jellies_r0_*`, engine runs `renders/private/jellies_r0_*`; the deciding pictures, the drafts of every experiment and the helper scripts are in `C:\Users\Greg\sm-aquarium\renders\check_jellies_r0\` (`pictures/`, `drafts/`, `scripts/`). What each try said:
1. **Carrier: road A.** The three sums reach the grade unmixed and signed, in the still and in the real engine (0.77, FXAA, game mode): `|lit + warm - depth| / depth` 0.0004 in the middle, 0.007 at the 99th hundredth (edge pixels, mixed after the grade by the smoothing); no finished sum under nought. The post material reads `Tint` from the collection. Thin parts within 3 codes of today's; piles stop at tissue colour (15 to 20 codes under today's white). With colour by density (draft `e1c`, the plan's second tuning): saturation 0.19, 0.42, 0.55, dim third 0.53, bright tenth 0.16. Cost nothing: 13.6, 13.7, 13.6 ms against 13.6, 13.8, 13.6.
2. **Depth: there, but only with the velocity pass.** Animals and specks are in the scene's depth at the grade's place, still and real engine, as solid outlines of whole sheets (the fringe's curtain too, not its hairs). Built without velocity the depth is empty: that pass is what writes it. It costs **1.4 ms** (13.6 to 12.2) and nothing used it (the TVs smooth within the frame; the picture is the same to the last pixel without it), so **it is off** (`materials()` in `aq_jellies.py`; `jellies_still --velocity` brings it back).
3. **Numbers: (a) and (b) are in the tree, as the first publish.** (a) as written (`Depth.w` 0.63) dimmed everything: the twelve north animals stand 14 to 80 cm behind the glass with lamp 0.58 to 2.5, so at power 1 the brightest keeps its place at **0.75**, not 0.63. (b) holds the nearest body at `Depth.w` 1.6. Together: `Lamp.y` 1.0, `Pale` 0.8, 0.35, `Depth.w` 1.2. Saturation 0.15 to 0.42 in the middle; brightest to dimmest animal 2.1 to 4.4. (c) `Gel.y` 0.18 alone is a small change (a slightly clearer dome): left for stage 4.
4. **Spare value: there.** `M_JellyMoon` compiles with two more floats from vertex to pixel, and a still with them is the same to the last pixel. Stage 4 as written.
5. **Gonads 1/8 turn: dropped.** The arms do root where the rings are (turn 0.126 of a quarter, from the still's points), but turning the rings changes nothing a viewer can see: the four arms leave the mouth as one bunch and trail to one side, so no face-on animal shows a cross either way (gonad depth under an arm's sheet 31 % now, 29 % turned, 24 animals, two moments).
6. **Smoothing off: leave it.** 0.7 ms cheaper (12.9 to 13.0 against 13.6 to 13.8, 2 gaps in two of three runs), but every mesh outline is stair-stepped: the dome's silhouette and the arms' edges are geometry, not shader lines.
Left the plan in one place: the experiments were drawn from drafts (`jellies_still --draft FOLDER`: the folder's files over the tree's, in the project, for that one command, and the tree's own put back), so the shared tree never held an experiment.

### Stage 1: one resolve, colour by density, lamp and water in full

**Class:** shader and numbers, and one input of the post material. **Files:** `jellies_light.hlsl` (its last two lines), `jellies_grade.hlsl`, `jellies_speck_light.hlsl`, `aq_jellies.py` (`grade()`), `jellies_export.py` (`LOOK`: `Lamp.y`, a new vector for the colour), `jellies_shader_check.py` (the grade's inputs).
**Build.**
1. The three sums: `depth` = all of it (the gel's signed value too); `lit` = gel and tissue times the light that reaches them (`Tell.x`, the day's boost); `warm` = the gonads times the same. Specks add to `lit` only.
2. The grade, once a pixel: `a = 1 - exp(-depth)`, `k = a / depth` (1 where depth is 0; depth held at 0 or more); saturation from thin to dense by `(1 - a)^p`; `light = colour x lit x k + Warm x warm x k`; then the camera's `1 - exp` and the rest as now. Start from my second tuning: thin 0.92, dense 0.10, p 0.8, the hue's brightness held as in `combine.py`.
3. `Lamp.y` 0.5 to 1.0, the exposure retuned so the brightest animal stays where it is. Dimming now acts on light by itself.
4. Gonads 1/8 turn, if stage 0 kept it.
**Look for.** One animal's middle saturation 0.45 to 0.7 (now 0.15); dim third more coloured than bright tenth by 0.2 or more; brightest body to dimmest 4 times or more (now 1.9 to 3.2); a far animal's lines dim with its body; the near animal's codes about as now; nothing at 250 or more but lines; bodies under the HDR knee (screen light 0.6). Both ends of the lamp's drift (`--tint`) and the day (`--body 2.2`).
**Clip.** Colour steady from frame to frame where sheets cross.
**Cost.** One exp, one division, one power a pixel: within 0.3 ms of the baseline.
**Could go wrong.** Too much exposure gives flat pale discs (I did it). Thin parts too strong read as a tinted filter, most of all at the violet end: lower the thin saturation before anything else. Bottom animals too dim by day: `Lamp.y` 0.75. A pixel of negative depth at a bell's edge. The specks' glints lose their whiter flash, because a speck has no depth and so takes the full hue: let a glint add a little depth of its own.
**Fallback.** Road B.
**1 Jan, from stage 0.** Road A. Start from `check_jellies_r0/drafts/e1c/` (light, speck light, grade, `aq_jellies.py`; the check tool with the grade's new inputs and `--sums` is `scripts/jellies_shader_check_carrier.py`). Three things the plan did not know:
- **Two roll-offs in a row take the HDR away.** With the resolve and then the camera's `1 - exp`, nothing passes the knee: the north view's brightest point was 176 nits (today 680 to 750), the 99th hundredth 118 (today 150 to 165). The resolve already saturates, so the camera's curve must be nearly straight up to a shoulder. Draft `e1d` has one (`v / (1 + v^4)^(1/4)`), written and not yet drawn anywhere: try it first, and measure nits from the engine's HDR video (`scripts/hdr.py`, `hdr2.py`), not from a still.
- **The numbers in the tree are stage 0's stand-ins.** `Pale.x`, `Pale.y` (0.8, 0.35) fake the hue a sheet at a time and `Depth.w` 1.2 holds 1.6 for it. With colour by density in the grade, `Pale` goes back to meaning the gonads only and `Depth.w` to about 0.75 (`Lamp.y` stays 1.0). The drafts were tuned at `Lamp.y` 0.5, `Depth.w` 1.0: retune the exposure on the nearest body.
- **The blue-green end of the lamp is the strong one here, not the violet:** with stage 0's numbers a side-on animal's saturation is 0.53 there (0.42 at the scene's blue, 0.32 at violet) and the gonads lose their peach. Judge the thin saturation at that end. Item 4 (gonads 1/8 turn) is dropped.

**Stage 1, done (1 Jan, 20:00 to 22:10).** In the tree and the build project (they match); not published, not committed. Stills `renders/unreal/jellies_r1_n`, `jellies_r1_s`; engine runs `renders/private/jellies_r1_*`; pictures, the clip, every script and the text I started from: `C:\Users\Greg\sm-aquarium\renders\check_jellies_r1\`. The private project's set is `r1`. What was built is in `jellies.md` (stage 1's paragraph) and in the comments of `jellies_grade.hlsl` and `LOOK`. **Where I left the plan, each because a picture said so:**
- **Not `(1 - a)^p` mixed with white, but each colour by its own power** (`pow(hue, sat)`). Mixed with white, red and green rise together and the gel is lavender: a tint laid on the animal, flatter than stage 0. A camera's blue pales through azure, green ahead of red, and that reads as light in the animal. `Hue` 0.92, 0.08, p 1.7, hue brightness 2.0. The plan's tuning (p 0.8) was an even wash.
- **All light left the depth sum:** the lamp, the day, `Glow`, `Depth.w`, the side turned to the lamp and the gel's lamp-side share are in `lit` and `warm` only (the gel has a second signed sum for it). Depth is stuff alone.
- **Only a quarter of the gel's depth counts as stuff in the way** (`Film.w`): at all of it a dome was one chalky fill.
- **The paling is held back in dim light by half** (`Film.z` 0.5; the plan: by density alone). At 0 a pile of dim animals is grey-cream, pale and dark at once; at 1 a far animal is blue all through and, sharp as it is, a flat disc (I built that first, and it was worse than stage 0).
- **The camera is straight with a shoulder** (`Film` 1.3, 6), not `1 - exp`: stage 0's finding. A harder shoulder (9) put whole dome limbs at 350 nits in the engine's recording.
- **A soft ceiling on the light one animal takes** (`Lamp.w` 1.25, in `jellies_place.hlsl`), and the day's boost under it (`Body` now goes to the vertex shader, not the pixel shader). With `Lamp.y` 1 and a straight camera the bodies right under the bar, and every near one by day, were white patches.
- **The lamp's colour is stretched half-way to full** (over the root of its largest part), and no purer than the scene's blue (a floor of 0.04): the blue-green end is now as saturated as the blue (0.62), not the strongest colour of the drift.
- **Specks:** their light into `lit`, a depth of their own by whiteness so a glint is paler; `Speck` 0.62. As bright as before; the ordinary ones a little bluer (0.74, was 0.64).
- **Measured against "look for"** (Unreal stills, north): middle saturation 0.63 (stage 0: 0.42), side-on animal 0.56 and from 0.38 to 0.72 inside it (0.32 to 0.42); dim third 0.68, bright tenth 0.40; brightest body to dimmest 10; codes 88/133/208/241 (75/125/204/240); 250 or more 0.02 % of lit; far water 1. In the engine's HDR recording: middle 16 nits (20), 99th 185 (205), most 565 (790), over 200 nits 0.8 % of lit (1.05 %), one patch over 300 nits of 880 px, where the limbs of two overlapping domes cross (470).
- **Not reached:** the flat fill of the dome (stage 4), and the gonads on dim animals, which are brown (stage 5).

### Stage 2: the arms

**Class:** vertex and pixel shader, on today's 200 x 14 mesh and today's points. **Files:** `jellies_move.hlsl` (`JELLY::arm`), `jellies_place.hlsl` (part 3, and the loose threads that call `arm`), `jellies_light.hlsl` (part 3), `LOOK` (`Fold`, `Arm` mean new things: say so in the comments).
**Build.** `look3-form.md` 2.1 and 2.2 as written: the pod's outline on the whole of the world's sheet, the V fold, the slow twist, the gathered lips as a meander in three sizes (two bent, the finest drawn as a tilted normal), the dense middle, sheer lip, rolled scalloped hem, fingers as a comb. Then gel's slab term on it (`look3-gel.md` 2.2), from the arm's true normal and `Lit.z`, skipped under a depth of 0.05. **The bend response stays at 1** (stage 7). No torn arm yet. First on the processor beside `check_jellies_look3_form/arms_pair_10.png`.
**Look for.** From the side no zigzag: rounded ruffles, a few overhanging, in bunches. A broad smooth flat with a denser middle; hem over middle 3 to 4.4 (now 2.1 to 2.6); tight crimps of 0.7 to 1.3 % of the bell's width over a few big waves. Folds with a lit and a turned-away side. No bright tangle at the mouth. On the second level of detail no pop.
**Clip (needed).** One near animal through a beat and a glide at the TV's size, and the same on the processor: the frill rides the sheet, nothing crawls, edge-on loops do not sparkle. Beside the film at 24 to 31 s, and beside the clip the owner accepted: the arms trail as before.
**Cost (R).** 1 to 2 ms on the P4000: arm area 1.28 times, 1.6 times the arithmetic a pixel, twice a vertex.
**Could go wrong.** Thorns and stars, if any height is set by guess (form's first try): take every ratio from the meander. A knot where two overhanging sizes cross: only the middle size passes 1.57. The whole sheet's width makes the mouth brighter. form's own prototype was still stringier and busier than the target: try fullness 1.3 and a wider lip before calling it done.
**2 Jan, from stage 4.** The arms, threads and hairs already take the bell's shade (`Lit.w`, from `jellies_place.hlsl`: 0.71 under the bell to 1 in the open, even, no ring's shadow). There is no free place left from vertex to pixel and a new one costs 2.5 ms (section 2): whatever the arms need at the pixel must come from `UV0`, `UV1`, `Tell` or a number already carried. Room is 2.0 ms and the study put the arms at 1 to 2: time the first draft before tuning it. The arms are now a deeper, flatter blue than the bell beside them, more so than in stage 1, since the bell's body is paler.
**Stage 2, done (2 Jan, 00:20 to 01:40).** In the tree and the build project; not published, not committed. Left the plan in one thing: the hem is not pushed out of the lip's plane (form 2.2 as written draws fins); each fibre of the lip keeps its length and curls, and a wave is held to 0.6 of the lip's width. Seam at 0.60 of the half width (0.35 ate the blade; the study's 0.55 with a power gave fins). `Fold.z` 1.3 is the fullness, `Fold.w` 22 the middle ruffle's waves (big 0.45 of it, crimp 3.1 times); `Arm.z` 3.4 the blade's depth. Carried for the arm in free places: `Lit.x`, `Lit.y` (its direction against eye and lamp), `Tell.z` (half width). Not built: the fingers' comb, the plan's hem-over-middle measure. Falls short of his picture in how dense and deep the frills are; that is the mesh (14 across, lips 4 columns) and stage 7's, not numbers: at fullness over 1.3 the cap, not the fullness, sets the height.

### Stage 3: depth in the tank

**Class:** post material and engine settings. **Files:** `jellies_grade.hlsl`, `aq_jellies.py` (`grade()`: the depth; `post()`: the bloom's sizes and tints), `jellies_export.py` (`SCENE`), `jellies_place.hlsl` and `jellies_light.hlsl` (widened lines).
**Build.** The gather (`look3-camera.md` section 5, "a pass of our own"): 12 to 16 fixed taps, each spread by its own blur disc from the scene depth, each resolved to light and then averaged; sharp from the glass to 0.45 m; 30 mm; at most 15 px in 4K, scaled with the picture. The bloom as a halo: the first one or two sizes only. Widened lines keep their light (section 1). Specks stay points.
**Look for.** Beside `check_jellies_look3_camera/33_deep_proposed.png` and my `layers_deep_whole.png`: the nearest animals' fine detail unchanged; the silhouette's step from about 0.5 % of the bell's width (nearest) to about 3 % (furthest); in a crossing group the rear animal reads as behind. **Water exactly 0 more than 120 px from anything lit**, at most 2 codes more within 10 px.
**Clip (needed).** An animal swimming from front to back: no step at 0.45 m, no boiling (the taps are fixed, nothing hides noise here), no pumping halo.
**Cost (R).** 1 to 2.5 ms on the P4000 at 0.77. Over the line: 8 taps, then halo only. A half-size pass in the plug-in is the lead's, and only if the look is wanted and cannot be paid for.
**Could go wrong.** One depth a pixel: a far animal stays sharp inside a near one's outline. All of the black water gathers too. Moving, it may read as a filter or a model: start at 0.6 m or 20 mm. If anyone ever turns the engine's own depth of field on: `r.Translucency.AutoBeforeDOF -1` first.
**1 Jan, from stage 0.** The depth is there, so the gather can be built as written, but it needs the velocity pass back (`materials(velocity=True)`): **its price is its taps plus 1.4 ms**, and the room is 3.1 ms. One depth a pixel is the nearest sheet's, fringe curtain included, so the blur disc of the fringe is the curtain's, not a hair's. The halo alone needs no depth and no velocity.
**1 Jan, from stage 1.** The grade now gets three sums, not colour, so **gather the sums and resolve once** (they add; a tap is three floats): "each resolved to light and then averaged" is no longer needed, unless a near opaque thing must hide a far one. Once far animals are soft, try `Film.z` towards 1 (a far animal blue all through): sharp, that was a flat blue disc. Judge HDR by the pass's own rule (section 2): a gather spreads the bright lines of near animals, which lowers their brightest colour.
**2 Jan, from stage 4.** Room is 2.0 ms, and the gather as written needs its taps plus 1.4 ms for the velocity pass: it does not fit unless room is found first (section 2, the [try] on carried values). The face-on animals are the flattest thing left and most of them are the far ones: a far wall that is soft would help them more than anything stage 4 could do.
**2 Jan, from stage 2.** Room is now 5.5 ms (section 2): the gather with its velocity pass (taps plus 1.4 ms) fits. The arms' blades are large pale areas now, so a far animal's arms will take the blur well; watch the patch where two blades cross a face-on bell (587 px over 300 nits at 4K) when anything is brightened.

### Stage 4: the bell, a glass body

**Class:** shader and numbers. **Files:** `jellies_move.hlsl` (`bell()`), `jellies_place.hlsl`, `jellies_light.hlsl` (parts 0 and 1), `LOOK` (`Gel`, `Power`).
**Build.**
1. Glass: `Gel.y` from 0.40 to about 0.18; thickness `0.21 R x (1 - u^4.5)`, times 0.85 to 1.15 by animal, the same shift for both sheets; the under sheet's ground down until the plateau is the faint inner bowl.
2. The far wall's drawing dimmed to about a third (`Front`).
3. The bell's shade (`look3-gel.md` 2.3): one ray against the bell's ellipsoid a vertex, the wall's depth over the cosine, ring and gonads spread to twice their width, the lamp's fill 0.3 as the floor; on arms, threads and the under sheet's tissue. Dense sheets lifted as milky (2.4, first line).
4. The keeper's canal dots: find them in a 120-frame processor clip and mend the canal's filter.
**Look for.** On a side view (tells' `lines.py`): a line at the silhouette 1.6 to 2.2 times the plateau, a fall to 0.4 by 5 to 8 % of the width, a clear band of about a tenth of the width at the crown. The animal's dimmest tenth at code 11 to 36 (now 43 to 74), 5 stops or more. Arm roots under the bell dimmer than the tips; the hollow side of an edge-on bell darker; no hard line of the ring's shadow on the arms. Fine contrast from about 0.1 (near, thin gel) to about 0.02 (through the far wall).
**Clip (needed).** A beating, kinking bell near the glass: the shade must not swim or pop. A bell pressed on the glass: no hole. Canals steady.
**Cost (R).** Under 0.3 ms.
**Could go wrong.** Black holes, if the signed gel gets a weight that differs across one animal. Far animals turning into rings and lines with no body once the gel is thin: look at the three furthest. The thicker shoulder against the glass-press curve and the culling box.
**1 Jan, from stage 0.** Two spare floats from vertex to pixel exist (`drafts/e4/`): the far wall's `Front` and the shade can each have their own. `Gel.y` 0.18 by itself changed little in a still (`jellies_r0_3c_n`): it is the thickness curve and the shade that make the glass, not that number.
**1 Jan, from stage 1.** Colour now follows density, so whatever thins the dome also makes it bluer and dimmer, and whatever thickens the limb makes it paler: tune `Gel`, `Power` and `Film.w` (the gel's share of the depth, 0.25) together, on pictures. Most of a dome's depth is its two skins, not its gel (nearest side-on animal: 0.56 of which gel 0.08), so the even fill that still reads as a blue film is the skins': the clear band and the dim plateau need the skins thinner in the middle, not only the gel. `Body` and the ceiling are in `jellies_place.hlsl` now. The grade's numbers (`Hue`, `Film.x` to `.z`, `Warm`, `Pale`) are the post material's own: `jellies_still --vector` does not reach them, they need `jellies_export spec` and `--steps materials`. The still's kept moment has its top animals brighter than today's world.

**Stage 4, done (1 Jan, 22:15 to 2 Jan, 00:15).** In the tree and the build project (they match); not published, not committed. Stills `renders/unreal/jellies_r4_n`, `jellies_r4_s` (and `jellies_r4_own_n`: stage 1 with the dots mended and nothing else); engine runs `renders/private/jellies_r4_*`; pictures, clips, scripts, every draft and the text I started from: `C:\Users\Greg\sm-aquarium\renders\check_jellies_r4\`. The private project's set is `r4` (`r4_v1` to `r4_v3`, `r4m`, `r4p` are the cost experiments). What was built is in `jellies.md` (stage 4's paragraph) and in the comments of `jellies_move.hlsl` (`deep`, `mouth`, `through`, the skin's normal), `jellies_place.hlsl`, `jellies_light.hlsl` and `LOOK`. **Where I left this plan, and why:**
- **Item 4, the canals' dots, were not the canal's filter and a processor clip cannot show them.** `jellies_light.hlsl` threw its dice on `Tell.y`, the animal's number as it arrives from a triangle's corners; on a graphics card that trembles in its last bit, and the dice multiply it by 43,758: another canal, gonad edge and hair in every pixel, changing with every frame. The processor's interpolation is exact, so its pictures were clean. `k.own` is now put back on its steps (`floor(Tell.y * 25 + 0.5) * 0.04`, as `jellies_move` makes it). **Rule: nothing that comes from the vertex shader goes into `die` or `bumps` in the pixel shader unless it is put back on its steps there.** Look for it in Unreal stills at 8 times the size, never on the processor.
- **The numbers of the dome's edge are the owner's picture's, not item "look for"'s.** Measured the same way on his picture (`scripts/prof2.py`): the line 1.23 times the inside of the bell, the band behind it 0.38 of the inside, the line 3.3 times the band. "A line 1.6 to 2.2 times the plateau" drew an outline again. Reached (Unreal, north, two animals): 1.13 and 1.48; 0.31 and 0.42; 3.5. The dimmest tenth of an animal is at code 47 to 56 (stage 1: 57 to 70), not 11 to 36: the band is as dark as his and no darker. An animal spans 6.2 stops (5.6).
- **`Gel.y` 0.065, not 0.18, and the skin a true film** (`Power.x` 1.0 with 0.020, was 1.4 with 0.042 and a soft edge): stage 1's builder was right that the fill was the skins'. The silhouette's line is the pixel's mean of 1 / cos plus a two-pixel line (`Rim.w` 0.10); the inner bowl is the under sheet (`Power.y` 3.0). `Film.w` stays 0.25.
- **The skin needed its own normal before any of that showed.** It had the under sheet's, up to 6 degrees out where the gel is thick, and the line was lost on the shoulder. Now from the second differences of the spline (`thru_dd`), with a guard against turning over at sharp creases. `jellies_shader_check move` reports nine tenths of the normals, and does not sample the seam: a fault next to it was found by the shade flipping, not by the check.
- **Item 3, the shade, is not a ray against an ellipsoid.** Built so first (a surface of second degree through crown, middle ring and rim, the ring's and gonads' shadows spread): the picture was as the study said, faint, and it cost 4.5 ms. It is now the bell's mouth as a disc from four rim points (`mouth`, `through`): the wall turned from the lamp, and whatever lies under the bell, take one even wall's share, 0.71 of the light at `Shade` 2.0, 0.30. Same picture within 0.4 codes in the mean. **It must be continuous in the point and in the direction:** written with an "over or under the rim's plane?" it popped by its whole range at one fringe vertex in ten. Test it as `scripts/veilclip.py` does (every vertex over 120 moments), frames do not show it.
- **Item 2, the far wall, uses the same disc:** the under sheet's drawing is a third (`Shade.z`) where its inside faces the eye and the way to the eye does not go out at the mouth (`Nrm.w`).
- **The exposure is as it was, and the picture is dimmer for it:** a body's middle 11 nits in the engine's recording (16), because the fill is gone from the domes. `Depth.w` 0.81 and 0.88 put rims and gonads over the HDR knee in patches of 300 to 700 px. For the owner's eye.
- **Measured against "look for":** the gel at the crown is 0.09 to 0.12 of the bell's width by its geometry (asked: a band of a tenth; the move check holds the skin to the curve). No hole in 14 looks at bells 0.27 cm from the glass. The carried shade runs from 0.71 under the bell to 1.0 in the open on arms, threads and hairs (read at every vertex; not measured in a picture, where it is faint). Not measured: fine contrast through the far wall.
- **Not reached:** a face-on animal is as flat as before (the glass shows from the side only); the band is one even blue with no lit side (that is the gel's own light by the lamp's direction, `Gel.z`, left alone).

### Stage 5: bodies inside it, and no two alike

**Class:** shader and numbers. **Files:** `jellies_light.hlsl`, `jellies_noise.hlsl` (`edge`), `jellies_move.hlsl` (`bell()`), `jellies_place.hlsl`.
**Build.** Gonads in the pixel shader by `look3-form.md` section 4: nearly closed loops of uneven width with hooked ends, each its own size and opening; the lookup shifted along the view for a lift of 0.055 R (held to 0.08); lit from the lamp's side across the tube; their glow into the warm sum (`look3-gel.md` 2.4, second line). Then each animal's own numbers from its seed (form sections 3 and 5): gonad fullness, eight unequal lobes, curl, oval, crown off the middle, a dent in four of ten, a cleft in one of six, fringe clumps and lengths, arm fullness 0.65 to 1.35, a torn arm in one of five. Not the gonads' hue. Canals that join a neighbour only if there is time.
**Look for.** Six face-on animals in one still beside `check_jellies_look3_form/animal_six_10.png`: cousins, not copies; no even drawn C.
**Clip.** As a bell tilts the gonads shift against canals and outline, steadily.
**Cost (R).** A few hashes and one exp on the bell's sheets.
**Could go wrong.** Gonads as strings of pearls (form saw it: crinkle 0.004 or less). The lift running away at a grazing angle. A dent or cleft that reads as broken when the bell is shut.
**1 Jan, from stage 0.** Do not turn the rings (stage 0, 5). The arms read as one bunch because they leave the mouth together: if a face-on animal is to show its four arms, that is stage 2's (the arms' roots), not the gonads'.
**1 Jan, from stage 1.** The gonads' light is its own sum and its colour is added over the gel's, which is blue: on a bright animal they are cream-peach, on a dim one brown (a dim orange is brown on any screen). `Warm` is now 1.15, 0.72, 0.48. Making the gel pale under them changed little (tried). What they need is their own glow and their form, as this stage has it; judge them on the three dimmest animals, not the nearest.
**2 Jan, from stage 4.** The inner bowl is now the body (`Power.y` 3.0) and what is wrong with it shows more: a bright hard outline (the under sheet's own limb and the margin's line together) and a fan of ruled canals over its whole face, where the owner's picture has a soft pale body and short fine lines near the margin. The stomach is no longer tied to `Power.y` (0.09 of its own). Each animal has its own gel thickness (0.85 to 1.15, `die(seed, 21)` in `jellies_move`): take other dice for other things. Any new dice in the pixel shader go on `k.own`, never on a carried value (stage 4, the dots).

### Stage 6: meshes

**Class:** meshes on today's points. **Files:** `jellies_export.py` (`LEVELS`, `MOST`, `SWITCH`), the three shaders for the new parts, the contract's mesh line (tell the jellies' lead). A mesh under work has another name until the publish.
**Build.** Arm 240 x 18, columns closer at both hems, the keel a column. Gonads as four tubes with pouches (about 4,600 triangles) on the nearest level, placed by `bell()`. A second lip inside each lip (200 x 5), only above about 450 lines: that needs a level between. A second fringe curtain last, if at all.
**Look for.** The tightest loops round, not faceted; lips in layers as in the target; tubes bright along both edges.
**Cost (R).** Nearest level from about 37,000 to at most 69,700 triangles; second lips add 0.72 of an arm's area in overdraw. The line decides whether the second lips stay.
**Could go wrong.** A pop at the new level; triangles under 2 px sparkle.

### Stage 7: frills that live (only after the owner has seen stage 2 moving)

1. **Shader only:** the gather follows the world's edge length against its middle (`look3-form.md` 2.3). Judged in a clip beside the film. If it pumps with every beat, narrow its range before giving it up.
2. **Points from the world, only if the frills still look pasted on:** two limp lip strands an arm, simulated as the rim threads are (112 points, the row 1,232 to 1,344). The contract's section 0 changes: the jellies' lead first. `jelly_sheet.py` and `world/jellies.py` are live files: a scratch copy, and the world's step timed against its 6 and 12 ms. The strands must not pull on the arm: prove the bell's and arms' points equal before and after on the port's recorded scenarios, so the swimming cannot have changed.

**2 Jan, from stage 2.** The gather's height is `om` in `JELLY::arm` (per size, from `Fold.z` and a slow noise along the arm) and the fibre's curl follows from it, so the bend response is one multiply on `om`. The world's edge over middle is 1.05 to 1.29 an arm (measured on the world at 40 s), a narrow range: scale it before use. Two lip strands from the world would also cure the flat blade between the lips, which is the thing still most unlike his picture.

## 4 What not to do

- **No softening of the whole picture, no grain, no veiling glare, no motion blur, no big discs for the specks, no engine depth of field.** Each was drawn and rejected (camera, tells).
- **No wide halo.** Water at 0 beyond 120 px is tested at every stage.
- **No glint, no rim highlight, no refraction.** The animal's index is the water's.
- **No backdrop, lit water, fog or rays.** The target's teal water and its discs are its own.
- **No second hue** but the gonads' peach; no hue that differs by animal; no colour that follows the beat.
- **Nothing on a clock.** Every noise is keyed to the sheet's own coordinates and the animal's number. No frill that waves by itself.
- **Nothing that touches the swimming** before stage 7: not the world, the stroke, the arms' length or taper, the bell's depth.
- **No blur inside the animals' shader beyond 2 px.**
- **No smoothing over several frames** to hide shimmer: it made fog of these layers on 24 Dec. Mend the line's filter.
- **No new texture** (the 4060's memory). No Substrate, sorted pixels, lit translucency with the engine's shadows, or single-layer water (`look3-gel.md`, "set aside").
- **No effort on canal spacing; no muscle rings** (they read as a contour map).
- **Do not trade away the nearest animal's crispness.**
- **Do not run `jellies_still --steps points` again** without saying so: every stage's still must show the same twelve animals.

## 5 How a stage is judged

**Stills.** The still's own level, 2560 x 1440, clean, the same twelve animals as `renders/unreal/jellies_look_n4/0000.png`, named `jl3_<stage>_n`; and one as live for the south view. Set beside the stage before, never judged alone.
**Crops at 1:1** (boxes on the 2560 x 1440 still, drawn on it in `check_jellies_look3_plan/crop_boxes.jpg`; check them on the day):

| crop | about | judges |
|---|---|---|
| the side-on animal | x 1480 to 1840, y 500 to 890 | the bell's profile, arms from the side, fringe |
| the face-on animal | x 1110 to 1340, y 790 to 1000 | gonads, canals, lobes |
| the crossing group at the top | x 1200 to 1720, y 160 to 600 | piles, front and behind |
| the small animal at the left | x 350 to 560, y 540 to 830 | a far animal: colour, softness, whether it is still a body |
| the pile at the bottom | x 1180 to 1600, y 920 to 1400 | the keeper's "pale tangle" |

**Numbers**, by the tells study's own scripts (`check_jellies_look3_plan/tells_code/`: `tells.py`, `lines.py`, `nearfar.py`):

| measure | now | aim | stage |
|---|---|---|---|
| middle saturation of one animal | 0.13 to 0.17 | 0.45 to 0.7 | 1 |
| dim third less bright tenth | 0.04 to 0.08 | 0.2 or more | 1 |
| bodies, brightest to dimmest | 1.9 to 3.2 times | 4 to 10 times, by lamp and distance | 1 |
| arm, hem over middle | 2.1 to 2.6 | 3 to 4.4 | 2 |
| silhouette step, nearest to furthest | 1.9 times, not by distance | 0.5 % to about 3 % of the bell's width, by distance | 3 |
| light 2 % of a bell outside the silhouette | 0.11 % | about 0.5 % | 3 |
| the nearest animal's fine detail | 0.18 (camera's measure) | unchanged | 3 |
| line at the silhouette over the plateau; the fall | 0.85 to 0.94; none | 1.6 to 2.2; to 0.4 by 5 to 8 % of the width | 4 |
| an animal's dimmest tenth; its range | code 43 to 74; 3.4 stops | 11 to 36; 5 or more | 4 |
| fine contrast in the gel | 0.05 to 0.15 on every animal | 0.02 to 0.1, by view and distance | 4 |
| water beyond 120 px of anything lit | 0 | 0 | all |
| P4000, north view | 13.3 to 13.7 ms | 15.5 or less, at 0.77 | all |

**Beside which pictures.** Always the owner's target (`C:\Users\Greg\sm-aquarium\review\jelly-target.png`; look, never copy into the repo). Then the stage's own: 1, `tells_fakes/whole_ours_above_together.png` and my `layers_deep_crop0.png`; 2, form's `arms_pair_10.png` and `beside_target.png`; 3, camera's `33_deep_proposed.png` and `sheet_deep_crops.png`; 4, gel's `cmp_side.png` and `terms_b.png`; 5, form's `animal_six_10.png` and `animal_face_10_2.8.png`. The photographs are for 1 and 3 only: the near animal is judged against the target, which is crisper and more lined than any photograph.
**Moving**, for anything fine or soft (stages 2, 3, 4, 7 always): a clip from `private_engine` at the TV's size, watched at speed and then as consecutive frames; the same moment on the processor for one near animal (`jellies_shader_check --near`); beside the film ("Blacklight Jellyfish in 4k", 24 to 31 s). A 1280 x 720 clip cannot show shimmer in hairs and canals.
**Not a builder's to judge:** HDR on a TV in a dark room, and the 4060. Say so in the note, and give the keeper the one thing to look at.
**Write down** in `jellies.md`: what was built, what was seen in each crop and in the clip, the timing pairs, and what still falls short beside the target. A "still not" that this plan covers is the next stage's job, not a closing line.

## 6 Parked, and what would bring each back

- **Unreal's order-independent translucency** (`r.OIT.Method 1`, `r.AVBOIT.NonNanite 1`; `look3-gel.md` section 4, step 2). Back if, after stages 1 to 3, crossing bells still read as a pale tangle in a clip. Then a trial on the P4000 only; its 185 MB at 4K needs the lead's yes for the 4060; the signed gel goes.
- **Finer arm points (40 x 7), the arms' length and taper, the stroke's sag and kinks, a deeper bell.** They change the swimming. Not in this plan.
- **The lamp's hue.** The target is cyan; the lamp drifts from blue to violet (`service/glow.py`, a live file, and the owner's own drift). Not a builder's change: for the keeper.
- **Canals that fork and join; rhopalia beyond a dot; the gonads' own hues.** After stage 5, if the face-on animal still reads as drawn.

## 7 Not known

- Nothing of this plan has run in Unreal, in HDR, on a TV, or moving. Every cost is a study's reckoning.
- My picture joins A and C only, on stills, with the animals combined the camera study's way. B and D have never been drawn on the scene's own animals together with A.
- Whether the glass bell holds up on black water: the target's glass is partly seen by the lit water behind it (`look3-gel.md` section 3). Stage 4 may have to stop short of the target's clarity.
- The crop boxes and the "now" figures are for the stills of 17:24 and 17:36; the first pass has not changed since.
- The tells study's photographs and most of its pictures are in scratch only (`/tmp/claude-1000/s/881950641706/scratchpad/jl4/tells/`), which a reboot clears. I copied its scripts and the eight fakes this plan names to `check_jellies_look3_plan\`; the photographs are not copied (three licences unread).

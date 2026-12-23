# Kelp, the sardine school, and a sand flat: research note, 23 Dec 2026

1. **Kelp: doubtful until one frond is drawn; good if it passes.** No usable giant-kelp model exists, free or paid. We grow our own from published measurements. Everything rests on that one generator.
2. **Kelp motion is solved.** A published node model ran here at 400 fronds in 1.1 ms. Plants sway about 0.55 m from side to side in our swell, most of it from mid-height up.
3. **Draw kelp with ordinary instances and a sway function.** It gives correct motion for the upscaler and moving shadows. Moving spline meshes are out: Unreal writes no motion for them.
4. **The school needs 3,000 fish at least; 5,000 is the target.** In test pictures 1,500 looks like a small shoal in empty water. 1,500 is plenty for the tight ball.
5. **The present Python can't carry it:** 16 ms a step at 3,000 fish and 24 ms at 5,000. A small compiled school took 0.9 ms and 2.3 ms on the same busy machine.
6. **The turning school almost vanishes when calm,** because silver sides mirror the water. The spectacle is a wave of light as fish roll, passed from neighbour to neighbour when the shark comes. Build that wave first.
7. **The upscaler probably hurts more than the video link.** In a CPU emulation, half-resolution drawing lost 37% of the brightest glints and a 40 Mbit/s encode 1 to 4%. The upscaler there was a simple stand-in, not Unreal's, so the 37% is a warning and not a measurement.
8. **Cast gaps:** no garibaldi, blacksmith or good leopard shark model. Garibaldi is nearly one flat colour, so recolouring a scan should work. The leopard shark needs saddles painted on a scanned relative.
9. **Sand flat: doubtful, cheap, and quiet.** Eels are simple tubes. The risk is an empty picture. One 40 second clip decides it.
10. **Every good fish scan needs a Sketchfab token.** Without one, kelp plants, rocks, sand and eels can still be built; the fish can't. The sand flat's ray can be bought instead (Part 3).

**Marks.** **V** = VERIFIED: source, code, picture or API reply opened, or measured or computed here. **R** = REPORTED, second hand. **G** = GUESS, or my design choice. Engine paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/`. Unreal was not run. Timings were taken at nice 19 on two cores of a laptop already loaded to about 10, so middle values are fair and worst cases are pessimistic.

**Screen sums.** Life size and eye 2.0 m back, as `open-water.md` settles: a 45 degree field, 3,084 px per radian at 2560 wide. Kelp uses an eye 1.5 m back: 58 degrees, 2,313 px. "Pixels" means on a 2560x1440 picture. At the present half-resolution setting the engine draws half that each way.

---

# Part 1. Kelp

## 1 The picture

**A clearing at the edge of a Californian kelp bed.** Gold columns rise from dark rock, blue-green water glows between them, broken light comes through the canopy, and one orange fish holds station low down.

Reference photographs, all looked at (V):
- **The aim:** columns, rock and one garibaldi: https://www.inaturalist.org/observations/197013266
- Colour, lit from above: https://www.inaturalist.org/observations/152644382
- Sun behind a plant, with shafts: https://www.inaturalist.org/observations/64050723
- **How a frond tip is built:** floats, ruffled blades, the unsplit tip: https://www.inaturalist.org/observations/111020045

The four are "all rights reserved": look, don't copy.

This is California, not the Indo-Pacific of the reef. Garibaldi and leopard sharks live there together with this kelp, so the cast is honest.

## 2 Setting and composition

| Thing | Value | Mark |
|---|---|---|
| World scale, eye | 1.0; eye 1.5 m behind the glass | G |
| Water depth | 6.5 m, the shallow inner edge | G |
| Eye height | 1.3 m above the bottom | G |
| Picture shifted up | about 5 degrees: from 12 below level to 22 above. The TVs hang 2 m up, so looking up is natural | G |
| Bottom comes into view | 6 m from the eye | computed |
| Canopy underside comes into view | 12.5 m from the eye, so it is hazy light and not detail | computed |
| Plants | 12 to 20 in view, spaced 0.1 to 0.15 per m² with one open aisle | G; measured beds are 0.11 to 0.89 per m² (V, Strong-Wright) |
| Fronds | 20 to 40 a plant, so 300 to 600 | V range, G total |
| Canopy | top 1 to 5 m of each long frond lying along the surface, trailing with the tide | V habit, G length |

**Layers:** one frond 1 to 2 m from the glass at an edge of the frame, crossing it now and then; boulders and understorey at 4 to 8 m; three or four full columns at 4 to 9 m; silhouettes at 9 to 15 m; blue-green beyond.

**Brightness.** Four good photographs have a mean luminance of 0.10 to 0.22, darkest 1% of 0.002 to 0.03, and brightest 1% of 0.5 to 0.8 (V, measured from small copies). Aim for mean 0.13 to 0.18, with near-black in the rock and holdfasts.

**Water:** greener and shorter-sighted than the reef. Visibility about 12 m (G). Mean picture colour in the references runs from sRGB (10,137,98) to (52,120,116) (V).

**Light under the canopy**
- One blade absorbs about 66% of useful light (R, Gerard 1984, via https://data-ww3.ifremer.fr/BIB/Wing_etal_LO1993.pdf).
- Undisturbed canopy passes 1 to 5% of surface light (R). A full canopy would be a dark room, so ours has gaps over the aisle.
- Flecks last from under a second to over a minute, and gaps open and close with the waves (R, https://link.springer.com/article/10.1007/BF00393004).

## 3 Cast

| Species | Count | Size | Speed and beat | Spacing and place | Mark |
|---|---|---|---|---|---|
| **Garibaldi** *Hypsypops rubicundus* | 2 or 3, far apart | 25 to 30 cm; reaches about 35 cm | Hovers and sculls with its pectorals, short dashes | Each holds 3 to 10 m² of rock all year, both sexes, with a shelter hole | R territory, https://www.frontiersin.org/articles/10.3389/fmars.2022.988158 ; G count |
| **Blacksmith** *Chromis punctipinnis* | 60 to 150 | 12 to 20 cm; max 25 | Nearly stationary, facing the current | Densest at the up-current edge of the bed; leaves shelter at dawn | R, https://fisherybulletin.nmfs.noaa.gov/sites/default/files/pdf-content/1980/784/bray.pdf |
| Kelp surfperch type | 15 to 30 | 12 to 20 cm | Slow, pectoral-driven | In and beside the columns | G |
| Olive or blue rockfish type | 4 to 8 | 25 to 40 cm | Hangs still at mid-height, slight tilt | Beside a column | G |
| Brown bottom rockfish type | 2 | 30 cm | Sits on rock, shifts every few minutes | Boulders | G |
| **Leopard shark** *Triakis semifasciata* | 1 | 1.2 to 1.4 m | 0.5 to 0.7 m/s, tail 0.75 to 0.95 a second. Webb and Keyes 1982 filmed this species: 0.55 lengths a beat, tail sweep 0.20 lengths, 0.77 lengths a wave (V). Test animals swam steadily near 1 length/s; larger ones tire at lower relative speed (R, jeb 151:175 and jeb 206:1117) | Low, along the sand edge and through the aisle | G |
| Señorita or similar, small and yellow | 5 to 10 | 15 cm | Picks at blades | Canopy and columns | G; no model found |

**On the screen:** a 28 cm garibaldi 4 m from the eye is 160 px long. A 1.3 m shark 5 m away is 600 px, about a quarter of the width (computed).

## 4 Logic

### Growing a plant: published numbers
From Jackson, James and North 1985, 26 Californian fronds (V, https://www.int-res.com/articles/meps/26/m026p261.pdf):
- **Blades on a frond:** `0.42 + 0.061 L`, L in cm. A 10 m frond has about 61 blades; some have over 100.
- **Where they sit:** use the paper's normalised curve. With x the blade number divided by the total, counted from the tip, the distance below the tip as a share of frond length is `−0.0046 + 0.77x − 2.5x² + 4.9x³ − 2.3x⁴` (92.5% of the variance). Half the blades sit in the top 22%; the lowest is about 87% of the way down.
- **Don't use the pooled formula** `26 + 4.0X + 0.089X² − 0.00028X³`, which this note first gave. The authors call it the worse fit. On a 10 m frond it puts all 61 blades in the top 5.4 m.
- **Blade area,** as a share of the biggest: `0.039 + 2.8x + 0.048x² − 7.3x³ + 4.7x⁴`, with x the fraction along by blade number. The biggest on a frond is `−0.45 + 0.38L − 0.000098L²` cm²: about 250 cm² on our longest (8.3 m) and 340 at 14 m. They sit **about halfway along; a tenth of the way from the tip they are a third of that,** and the lowest are small too.
- **Lengths on one plant:** the longest is about `1.4 × depth − 0.79`. In 6.5 m of water that is 8.3 m. For the rest, with x the frond's rank divided by the number of fronds, length as a share of the longest is `0.016 + 0.50x − 1.0x² + 4.5x³ − 3.0x⁴`. The simpler `−0.30 + 0.51 n` metres would make the 40th frond 20 m long, so it can't be used with 20 to 40 fronds in this depth.
- **Stipe:** round, rope-like, about half a centimetre thick (the scan of the paper is unclear at that figure). Blades alternate sides.

From FAO (V, https://www.fao.org/4/x5819e/x5819e0a.htm):
- A plant in an exposed place has 40 to 60 fronds and lives 2 to 3 years. A frond lives about six months.
- Bottom part ageing and bare, middle mature, tip young with one curved unsplit blade. The lowest 2 to 6 blades are a different, smooth, floatless kind.

**Build it so:** stipe with a slight twist; a pear-shaped float at each blade's base; a blade about 6 to 8 times longer than wide, with ruffled edges, corrugated surface and a random twist; lower third torn, patchy or missing. The paper implies about 15% of growth is lost to tearing. Fronds of one plant wind loosely into a column. Ten to sixteen different fronds, one holdfast generator, and mixed ages on each plant.

### Motion
**Model:** nodes joined by stretch-only links, with buoyancy, drag on relative flow, added mass and wave push (V, Strong-Wright and Taylor 2024, https://doi.org/10.1017/flo.2024.13, after Utter and Denny 1996 and Rosman 2013):
- `m a = buoyancy + ½ ρ (Cs As + Cb Ab) |u| u + tension + ρ V a_water`, where u is water speed relative to the node.
- Tension `1.91e7 × strain^1.41 × 4.1e-5 m²`; stipe drag 1.0; blade drag 0.87; added mass 3; blade area 3 m² a frond, 85% of it on the upper node; bending stiffness ignored. Eight links matched tank measurements.

**Run here (V as run):** 13 nodes a frond, four sub-steps, our swell (0.27 m, 7.2 s, 46 m) and 0.075 m/s of tide, 7 m of water. I used a much lower blade drag for streamlined bundles, 0.0148 against the paper's 0.87 (G), so amplitudes are provisional. **The checker ran both ends:** travel at the top goes from 0.56 to 0.81 m, and the shape of the height profile holds. The canopy trails further, 6.8 m against 4.9.

| Fronds | Middle step time | Result |
|---|---|---|
| 200 | 0.8 ms | |
| 400 | 1.1 ms | Links stretch under 2%; top speed 0.30 m/s |
| 1,000 | 2.6 ms | |

- Side-to-side travel from the bottom up, node by node: 0, 0.18, 0.32, 0.44, 0.51, then level at 0.55 m. **Plants bend in the lower half and ride with the water in the upper half.** A stem that swings like an inverted pendulum is wrong.
- The canopy part travels with the water and has no fixed place.

**Our swell belongs to the reef's depth.** 7.2 s and 46 m go together in about 4.7 m of water. At 6.5 m a 7.2 s swell is 53 m long (computed).

**What to ship:** fit a function to this run: height profile above, lag growing with height, amplitude from the shared swell. It is `sway.hlsl` with a different height curve. Then add:
- **Lean with the tide,** over tens of minutes, reversing twice a day or so.
- **Blade flutter:** a wave running down each blade, 0.3 to 0.8 a second, larger toward the tip, stronger in faster water (G).
- **Slack:** at the turn of the swell blades droop and overlap, then string out again. Drive flutter and blade angle from the water speed, not from a clock.

### Animals
- **Serve now:** `hover` for blacksmith, residents for garibaldi and rockfish, visitor route for the shark (V, `brain.py`, `streams.py`).
- **New:** columns as soft obstacles that move (a list of upright cylinders); "hang by a column" for surfperch and rockfish; the garibaldi's challenge.
- **Garibaldi's day (G):** patrols its rock, tends one patch, charges anything within about 1 m, returns to its hole. The orange fish chasing a rockfish twice its size is the small drama of this view.
- **Leopard shark:** three to six passes an hour, sometimes none for an hour. Low, unhurried, weaves between columns, shoal lifts a little. Never the same line twice.

**Over an hour:** the fleck pattern drifts, the lean changes, the shoal follows the up-current edge as the tide turns. **Over a day:** low gold light early and late, green at noon, blacksmith gone into the rocks at dusk. **Over months:** optional: a plant loses old fronds and grows new ones.

## 5 Assets, gaps, routes

**Kelp plants: nothing good exists.** Pictures looked at (V):

| Asset | Licence, size | Verdict |
|---|---|---|
| "Kelp with animation", cswindley, Sketchfab `22f71d83535c41c1bfa12b2d3e64af0e` | CC-BY, 49k faces, 2K, one clip | Right idea, floats and blades. Background quality only |
| "Animated Kelp", JosephWPugsley, `74c400fd4d81469199268ac27451d03f` | CC-BY, 7k, 1K, three clips | A spiky fan. No |
| Beach wrack scans, `c9b5ef07047a4b7a90a4ffd6930ec22c`, `31ee8745476b4d1db8f9030f5afa793d` | 242k faces, 4K (first) | Dark heaps. Colour reference only |
| "Giant Kelp Cluster 3D Model", Fab | $9.99, gltf | Thick and fleshy, wrong shape |
| "Giant Kelp Section", Fab | $5.99, fbx, glb | Wrong build. No |
| "Stylized Giant Kelp Forest", Fab | $17.99 | Cartoon |

**Route:** our own generator with the numbers above, and a blade texture from Megascans' free seaweed atlases (about 100 listings, V) or drawn in code. Likelihood of reaching the bar: **70% at 3 m and beyond, 45% at 1 m** (G). AI image-to-3D is poor at thin ruffled sheets (G); photogrammetry of living kelp is not practical.

**Fish.** All ffishAsia, CC0, still scans in dead colours, 4K textures; all need the token:

| Role | Scan and uid | Faces | Verdict from its picture (V) |
|---|---|---|---|
| Bottom rockfish | Spotbelly rockfish `0c9bdd05b04e428c8d05639e23109e48` | 933k | Best of the set. Use, with a new eye: the scan's is clouded blue, and its mouth is open |
| Hanging rockfish | Blueback seaperch `97a5468e21994160b93c10b643c1f777` | 706k | Fair stand-in for olive or blue rockfish. Mouth gapes, eye clouded, side fin crumpled |
| Surfperch | *Ditrema* `09f07baa8fa9496994aef0693ac7bec8` | 744k | Good, right family. Clean outline; faded belly |
| Opaleye | *Girella punctata* `94f65f083839472cba72a142265f0517` | 814k | Close relative of the real one |
| Passing shoal | Jack mackerel `db497866bbbf49eeb6c8e398c2757a38` | 686k | Good |
| Second rockfish | Yellow-body rockfish `d15ae0adf2224ea791beeace02a30af1` | 605k | Pinkish; recolour |

**Gaps**
- **Garibaldi: none on Sketchfab.** Take a deep-bodied damsel from the reef's own set, reshape it (blunt head, rounded tail lobes), and colour it one flat orange. Real ones are nearly one colour (V, photographs). 75% likely (G). Reference: https://www.inaturalist.org/observations/400050919
- **Blacksmith: none.** Grey-blue recolour of a *Chromis* body. 85% likely at 60 to 120 px (G).
- **Leopard shark: none good.** `ca64b16314d04a33844baccee4b5cf4e` is a 5.9k-face cartoon (V). Paint saddles and spots on a scan of the same family: *Mustelus manazo* `3bd6891c0d764f40ac5f49a9dad25f27` (996k, 4K, CC0). The sharptooth houndshark `51ab6c9026e1447aa8fb3b8094b4da50` is the same genus and a better shape (560k, 8K, one clip), but non-commercial. 65% likely beyond 3 m (G).

**With no token:** plants, rocks and light can be built and judged. The fish wait. That is enough for the first spike.

## 6 Engine

| Need | In 5.9? | Verdict |
|---|---|---|
| **Moving stems, correct motion and shadows** | Yes. Offset in the material, worked out for this frame and the last (`PreviousFrameSwitch`), as `sway.hlsl` already does. Nanite accepts it; each material states its largest offset (V, `Source/Runtime/Engine/Private/Rendering/NaniteResources.cpp:780`) | **Use.** Model each frond already leaning and bent, so the offset stays under about 1 m |
| Same, moved by a node table | A small texture with every node, now and before, read by the same material | Second step, for near plants only: tide reversal, a shark brushing past |
| Skinned instances with our own bones | Yes, now and previous bones per track (V, `Source/Runtime/Engine/Classes/Animation/AnimRuntimeTransformProviderData.h`; always writes velocity, `InstancedSkinnedMeshSceneProxy.cpp:68`) | Works, more plumbing. Keep in reserve |
| Spline meshes | Nanite sets last position equal to this one: "We don't currently support proper velocity with moving splines" (V) | **Rule out** |
| Dynamic Wind plug-in | Skeleton wind on the graphics card, push capsules, outside flow volumes (V, `Plugins/Experimental/DynamicWind`) | Tempting; no. Its defaults are wood, leaves and air, I saw no buoyancy, and it needs skeletons |
| Vegetation editor | Experimental and made for trees (V) | No |
| Blade glow | Two-sided foliage shading (V, `Shaders/Private/ShadingModels.ush:846`), used by our thin corals | Use. Strong yellow-green through-light, almost no blue |
| Thin edges | `r.TSR.ThinGeometryDetection`, off unless Nanite Foliage is on (V, `Source/Runtime/Renderer/Private/PostProcess/TemporalSuperResolution.cpp:344`) | Turn on and compare |

**Light through the canopy.** Don't rely on real canopy shadows to make shafts. Multiply the existing sun pattern by a canopy-gap mask that slides with the same swell; the floor, fish and shafts then agree for free. Near fronds cast real shadows.

**What we write:** the generator; the height curve and flutter in the sway shader; the gap mask; per-view sun, water, eye and scale (shared work already listed in `engine-and-tank-optics.md`).

**Cost (G):** 500 fronds at 30,000 to 60,000 triangles are cheap as Nanite geometry. The bill is overlapping moving two-sided blades and shadows redrawn every frame. Allow 4 to 7 ms at 1440p output on the laptop. **Unproven on two screens from a 4060.**

**Cheaper:** far plants cast no shadows, and beyond 10 m use fewer, wider blades. Don't use flat picture cards; they turn edge-on as plants sway.

**What the 32-byte record can't say:** nothing here. Plants are not animals. The shark and fish fit it.

## 7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Plastic ribbons: smooth, even, all one green | Corrugated, ruffled, torn blades; ages mixed; pale crust on old ones | Still crop at 1 m beside a photograph |
| Everything sways as one | Lag with distance along the swell and with height | Two columns 10 m apart are about 70 degrees out of step (computed from a 53 m swell in 6.5 m of water) |
| A tree in wind: tips whip, base still | The measured height profile; no motion faster than the water | Track a node: travel level above mid-height |
| Repeated plants | 10 to 16 fronds, varied twist, lean, bare lengths | Look for the same outline twice in a frame |
| Blades opaque and dull against the light | Through-light, and thinner blades near the tip | Backlit blade at least three times brighter than a front-lit one (G) |
| Sparkling edges, then a smear when a frond crosses | Correct previous position; steady-edge setting | Freeze a frame while a near frond crosses |
| Clean black background or empty green | Two more rows of silhouettes, specks | Cover the front plants: still a forest? |
| Fish swim through stems | Columns as moving obstacles | Log closest approach |

## 8 First spike, and what kills the view

**Spike: one plant, no fish, 30 seconds.** One full column at 3 m and one frond crossing at 1.2 m, sun behind, right water, right swell, through the real video path to a Frame TV. No token needed.

Before that, a still of one generated blade and one tip beside the reference photograph.

**Kill it if,** after two rounds, either holds:
- shown cold, the owner calls the near frond plastic, ribbon or "graphics";
- blades crawl or shimmer at 2.75 m and a higher drawing resolution to fix it breaks the frame time.

If only the 1.2 m frond fails, keep everything beyond 2.5 m and carry on.

## 9 Verdict, and what it shares

**Doubtful now, good if the generator succeeds, superb if the near frond does too.** By this note's own odds the near frond is less likely than not (45%), and no blade has been drawn yet. The light, depth and colour do a lot of work, and motion is slow, which helps both the upscaler and the link. The whole risk is in one object, and it can be tested cheaply with no downloads.

**Shares:** sway, sun pattern, water, `hover` and visitor routes with the reef; the school and thinner far water with open water; tall-plant sway with any planted tank.

## 10 The owner's questions

- **Ten seconds:** gold columns against blue-green, light moving, one very orange fish.
- **Ten minutes:** the whole forest breathes on a seven-second swell. The garibaldi has a home and defends it.
- **Tenth week:** the lean has turned with the tide; the shoal has changed sides; whether the shark came today.
- **Lit room:** yes, better than most. Strong silhouettes and bright gaps survive daylight. The dark rock goes flat.
- **Second screen:** the same bed 4 m along. Different columns, one swell crossing both. The shark leaves one and enters the other after about 4 to 7 s.

---

# Part 2. The sardine school of `open-water`

`open-water.md` owns the place, water, sharks and rays. This part is the school and its rare attack.

## 1 The picture

**A slow silver drum, wider than it is tall, hanging in blue, with a bright wave of rolling fish running through it as a shark goes past.**

- Flank reference, looked at (V): https://www.inaturalist.org/observations/70026215 . Nearly every fish is a slightly different brightness, and backs are plainly darker than sides.
- **Public tanks do this.** Rotterdam keeps about 2,000 small herring with sharks. They swim into the current, form cylinders, pancakes and balls, split into rings round a predator, and plunge together (V, https://delta.tudelft.nl/en/article/shooting-fish-barrel-no-aquarium). Nagoya keeps 35,000 sardines; well fed, they stopped making the tornado until tuna were added (R, https://soranews24.com/2013/03/31/what-do-you-do-when-aquarium-sardines-start-acting-fishy-you-call-in-the-tuna-squad/).

## 2 Setting and composition

**How many fish: settled by drawing it** (V as run). A crude CPU picture: 19 cm fish, middle spacing 1.3 body lengths, school centre 10 m from the eye, life size.

| Fish | School, width x height | Share of the picture's width | What it looks like |
|---|---|---|---|
| 1,500 | 4.8 x 1.9 m | 58% | A modest shoal. Water shows through. Not a spectacle |
| 3,000 | 6.2 x 2.4 m | 75% | A real school. **Least I would ship** |
| **5,000** | 7.4 x 2.8 m | 89% | Fills the window, edges lost in haze. **Target** |

- **Spacing is real.** Anchovies at sea: nearest neighbour 1.2 ± 0.3 lengths, 115 fish per m³ on average with a very wide spread (V, Graves 1977). Southern African sardine: about 30 per m³ on average, 2 to 233 (R).
- **Tight ball:** at 0.7 lengths, 1,500 fish make a ball about 2 m across and 5,000 about 3 m, both solid to the eye (computed). Real bait balls are 10 to 20 m and last under 10 minutes (R, Wikipedia). Ours is a small one.
- More than 5,000 buys little: fish at the back are lost behind fish at the front. Spend it on light instead.

**Pixels:** a fish 10 m from the eye is about 59 x 12 px; at the near edge of the drum, 93 px. Drawn at half resolution that is 29 x 6.

**Brightness:** the school must sit in front of water darker than its flanks. Mean 0.12 to 0.18; flashes 5 times the resting flank or more, on under 3% of fish in calm (G). In my pictures, with pale even water, the calm school nearly disappeared.

## 3 Cast

| Species | Count | Size | Speed and beat | Spacing | Mark |
|---|---|---|---|---|---|
| **Sardine** *Sardinops* | 3,000 to 5,000 | 17 to 21 cm | 0.2 to 0.35 m/s calm, about 1.1 to 1.8 lengths/s; bursts to 10 lengths/s | 1.3 lengths calm, 0.7 in a ball | R burst and routine rate: inputs to a computer model of 10 cm fish (PMC10361475), not measured there; G the rest |
| Shark | from `open-water.md` | about 2 m | 0.6 to 0.8 m/s | | |
| **Giant trevally**, attackers | 4 to 8 | 0.8 to 1.1 m | cruise 1 m/s, dashes 4 to 6 m/s | | G; hunters chosen in `open-water.md` |

## 4 Logic

**The present code** (V as run: the reef cast with one shoal raised to N, on the loaded laptop; the budget is 16.7 ms):

| Fish in the shoal | Middle | 1 in 100 worst | Largest part |
|---|---|---|---|
| 90 | 6.9 ms | 14 ms | |
| 1,500 | 12.9 ms | 22 ms | body motion 5.2 ms |
| 3,000 | 16.5 ms | 35 ms | body motion 7.6 ms |
| 5,000 | 24.2 ms | 45 ms | body motion 10.5 ms, neighbours 7.3 ms |

The visitors' shoal is already handled as arrays. Even so, rock checks and body motion made for reef fish cost too much.

**A school of its own** (V as run: compiled Python with `numba`, a grid for neighbours, a sixth of the fish deciding each step):

| Fish | One core, middle | 1 in 100 worst |
|---|---|---|
| 1,500 | 0.46 ms | 4.7 ms |
| 3,000 | 0.87 ms | 2.9 ms |
| **5,000** | **2.3 ms** | 32 ms |
| 10,000 | 8.8 ms | 54 ms |

- **Use one core.** Two were slower on the busy machine. The bad worst cases are other programs taking the core; run it as its own process and let the engine smooth over a late message.
- `numba` is a new dependency of the aquarium service. Plain numpy handled 1,500 in about 1.1 ms (`animals.md`), so it may do for 3,000.
- **Message size:** 5,000 records are 160 KB a step, 9.6 MB/s. Fine on one machine.

**Rules of the prototype**
- A drum-shaped guide: swim round a slowly drifting centre, with a push back beyond three quarters of the drum's half-width.
- Neighbours within 1.7 spacings: line up (1.3), keep apart (6, squared fall-off), drift together (0.25). At most 4 radians a second of turn.
- **Shark:** within the reaction radius, turn away and toward the shark's tail, up to 3.6 times the pace.
- Measured: school order 0.99 turning, 0.87 to 0.98 as the shark passes, closed again within 5 to 6 s. With a 1.6 m radius some fish came within 0.23 to 0.5 m of the shark's line, which is touching. **Use 2.0 to 2.5 m,** and add a hard limit.
- **0.99 is too perfect.** It will look like a machine. Real mills count as mills from 0.65 up. Among 300 shiners they held 45% of the time and at longest 21 minutes, with no preferred direction, a slow untidy middle and faster edge (V, Tunstrøm 2013, https://pmc.ncbi.nlm.nih.gov/articles/PMC3585391/).

**The wave of light: the most important new logic.**
- Real waves cross a school at about 7.5 m/s while the school itself moves at 0.3 m/s (R, Gerlotto 2006).
- They need fish to **copy a neighbour's roll**. In a simulation of 15,000 fish, reacting only to the predator made no wave and copying made one (V, PMC10361475). The 0.084 s delay is a setting of that model, taken from other papers, and no measurement of ours: tune it until the front runs at about 7.5 m/s.
- In my prototype each startled fish passes a weaker alarm to those within 1.7 spacings after 0.084 s, rolls about 50 degrees and rights itself in 0.35 s. It lit about 2,200 to 2,600 of 5,000 fish. That is far too many for a calm shark.
- **Tune two strengths:** a local shimmer of 100 to 300 fish for a passing shark; the whole school only in an attack. Now and then a small wave with no cause.

**Moods:** drum, long ribbon, flat pancake, loose cloud. Change every 4 to 15 minutes (G), and reverse direction only by passing through ribbon or cloud.

**The rare attack, 60 to 120 s, every one to three hours (G):**

| Time | What happens |
|---|---|
| 0 to 15 s | Waves run with no visible cause. The school darkens and draws in |
| 15 to 30 s | Spacing falls from 1.3 to 0.7. The drum becomes a ball |
| 30 to 80 s | Four to eight hunters circle. One dashes every 4 to 10 s: a hole, a fountain round it, a wave across the ball |
| 80 to 120 s | Hunters leave. The ball loosens and the drum forms again within a minute or two |

A few loose scales glitter and sink. No blood, and no fish visibly eaten: a fish hit in a dash is simply gone. Time the attack with `programme.py`'s gaps.

**Over an hour:** two to six shark passes through or beside it. **Over a day:** tight and bright at noon, looser and lower toward dusk.

## 5 Assets, gaps, routes

All ffishAsia, CC0, still, dead colours, pictures looked at (V); all need the token.

| Scan | uid | Size | Verdict |
|---|---|---|---|
| ***Sardinops melanostictus*** | `3ca7caa7f6e14bbb8c5e17381d5d8c39` | 709k, 4K | **Use.** Clean, bright silver, spots |
| Same species | `c62e1491ce5144358bacb09b9b539177` | 549k, 4K | Duller; second variant |
| Bali sardinella | `7d9b949777c143858ca178e82bee45c3` | 8K | Spare |
| Pacific herring | `e36819a39e5841f5971a01e1af6bf399` | | Spare |

- **At 29 drawn pixels the scan hardly matters. The skin's light does.** Three body shapes, sizes varied by 10%, about 500 to 1,000 triangles beyond 8 m.
- **Without a token:** a generated spindle body with a painted flank would do at this size. 80% likely beyond 6 m (G), and it must not come closer. "Sardine Swim" (`1c006b4427184eaba81d95d55ccf343b`, 2.1k faces) also sits behind the token.
- **No important gap.** The trevally belongs to `open-water.md`.

## 6 Engine

**Silver flanks**
- Sardine skin reflects all colours strongly at every angle, with little polarisation, and so matches the water behind it (V, Jordan 2012, https://pmc.ncbi.nlm.nih.gov/articles/PMC3496938/).
- **So: a flat side mirroring the water light, not a shiny metal lamp.** Feed the skin a simple formula for water light by direction: bright above, dark below, a sun spot. `fish_skin.hlsl` has silver already (V); it needs this formula, a flatter flank and a dark back. No reflection pass.
- **Roll does the rest.** Rest rolls of about 6 degrees, slow, different for each fish; 50 degrees in a wave.

**Cost of updating every fish**
- `SMSchool.cpp` rewrites every instance each frame in one loop, then calls `BatchUpdateInstancesTransforms`: another single loop with two conversions a fish (V, `Source/Runtime/Engine/Private/InstancedStaticMesh.cpp:4040`).
- About 150 bytes a fish: 0.75 MB a frame at 5,000. I expect 1 to 3 ms of processor time, off the graphics card (G). **Measure it with fake data first.**
- Fallbacks in order: split our loop over cores; three components of 1,700; have a compute shader write the instances from one uploaded buffer (V that the hook exists: `Source/Runtime/Renderer/Public/GPUSceneWriter.h`).
- Shadows: none from the school, except perhaps one soft dark patch. Leave it out of indirect light, as today.

**Does it survive the upscaler and the link?** Emulated on the CPU: 5,000 fish with a wave running, 60 frames at 2560x1440. "Half" is drawn at 1280x720 and rebuilt over time by a simple method, not Unreal's. Encoder x265, no B-frames, not the graphics card's. Read it as a guide (V as run).

| Stage | Error in the fish area | Fine contrast kept | Brightest 1% kept |
|---|---|---|---|
| Half resolution against a perfect picture | 32.1 dB | 84% | **63%** |
| Perfect picture at 20 Mbit/s | 34.6 dB | 99% | 93% |
| Perfect picture at 40 Mbit/s | 36.7 dB | 99% | 96% |
| Half resolution at 20 Mbit/s | 39.8 dB | 100% | 99% |
| **Half resolution at 40 Mbit/s** | 41.6 dB | 100% | 99% |
| Half resolution at 120 Mbit/s | 44.1 dB | 100% | 100% |

Each encode row is compared with its own input. The final link is about 40 Mbit/s at 4K, which per pixel is near the 20 Mbit/s row.

- **The school survives the encode.** The faintest far fish go first, which haze hides.
- **Sharp glints are what we lose,** in the upscaler. It leaves short streaks at the edge of the wave.
- Not tested: the second encode in stream_service, and the real encoder.

**Cures, in order**
1. Draw this view at 67 to 75% instead of 50%. Open water has little else to draw, so it can probably afford it (G).
2. Make flashes broad: a whole flank for 0.15 s or more, not a pinpoint for one frame. Slightly rougher silver.
3. Check that fish motion is right for the last frame, including roll. The present record carries roll in its rotation.
4. Try `r.TSR.ThinGeometryDetection 1`, watching for trails. Our fish skin uses the two-sided foliage shading model (V, `aq_materials.py`), and the setting's own help text gives foliage the fullest relaxation of history. On quick fish that may smear. If so, give the school a material with another shading model.

**What the record can't say:** nothing vital. Roll is in the rotation and burst is in the tail strength.

## 7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| A rotating machine: every fish on rails | Order 0.7 to 0.9; faster rim, slow untidy middle; stragglers | Log the order; fast-forward an hour and look for one steady spin |
| Grey confetti: every fish equally lit | Light by direction, dark backs, small rolls | In a still, neighbours differ by a factor of two or more |
| The calm school fades into the water | Darker water behind, light from above, one flank side brighter | Squint at a thumbnail: is there still a shape? |
| Twinkle at random, like static | Flashes spread fish to fish; few lone ones | Clip at quarter speed: can you follow the front? |
| Fish pass through each other or the shark | Hard shortest distance, 2 to 2.5 m reaction | Log: none under 0.4 lengths, or within 0.4 m of the shark |
| A hole shaped like a bubble round the shark | Fish go round and close behind, over 5 to 18 s | Shape is a teardrop, not a ball |
| All tails beating together | Own beat and size for each | Freeze and compare |
| Attacks too often | One to three hours apart, irregular | A day's log |

## 8 First spike, and what kills it

**Spike, in two steps**
1. **Fake data:** 5,000 spindles on a moving drum in the real app. Read processor and graphics time. No assets needed.
2. **The clip, 60 s:** 5,000 sardines against finished water, a shark through the side at 20 s, a wave running from it. Real TV, real link, at 50% and 75% drawing resolution.

**Kill the school as the main picture if** at 75% resolution the wave still reads as noise or sparkle at 2.75 m, or if 3,000 fish can't be updated and drawn inside the frame beside the sharks. Then keep 600 to 1,000 fish as a loose background shoal and let the large animals carry the view.

## 9 Verdict, and what it shares

**Good if the wave of light works, with a real chance of superb.** It is the most spectacular thing here and simulation is not the obstacle. Light on the flanks is. The calm state must be beautiful by itself, because it is on for 58 minutes in the hour.

**Shares:** the school module serves reef fusiliers, kelp shoals and any jack school. The water-light formula improves every silver fish.

## 10 The owner's questions

- **Ten seconds:** thousands of fish, turning as one.
- **Ten minutes:** the shark opens it and it closes behind. A shiver of light with no visible cause.
- **Tenth week:** its moods, and which one it is in today. The attack is still rare enough that people call each other in.
- **Lit room:** yes for the drum's shape and the wave. The far half of the school washes out in daylight.
- **Second screen:** the same school. At 5,000 the drum is 7.4 m wide and one pane sees 8.3 m at that distance, so one screen can hold all of it. Let its centre wander along the wall over 10 to 20 minutes. Often one screen has the school and the other has blue water and a shark coming. A wave that crosses both, 0.5 s apart, is the best use of the pair.

---

# Part 3. Sand flat (candidate, short)

## 1 The picture
**White sand under bright shallow water, light nets moving over it, and a hundred thin eels all leaning the same way.** Then a ray comes and they sink, nearest first. References looked at (V): https://www.inaturalist.org/observations/63630642 (posture and spots); https://www.inaturalist.org/observations/93330730 (a wide view: **they almost vanish against the sand**).

## 2 Setting and composition
- Life size, eye 2.0 m back and low, 0.5 to 0.6 m above the sand, so near eels stand against water and not sand (G). That is the cure for the wide-view problem.
- 5 to 8 m of water, visibility 20 m or more. One small coral head off centre with a few fish. Rippled sand falling away to blue.
- Mean luminance 0.20 to 0.30; one good photograph measured 0.30 (V). **This is the brightest view on the list, and so the best by day** and tiring at night.

## 3 Cast

| Species | Count | Size | Movement | Mark |
|---|---|---|---|---|
| **Spotted garden eel** *Heteroconger hassi* | 150 to 400 in view | test animals 18 to 30 cm long, about 5 mm thick | Plankton strikes at least 0.3 s apart | V, Ishikawa 2022, PMC9124482 |
| Larger *Gorgasia* | 20 to 40 near | 55 to 95 cm | Slower | R |
| **Stingray** | 1, passing | 40 to 60 cm disc | *Taeniura*: 22 to 55 cm/s, rippling edge, faster ripple at higher speed | R, jeb 202:3523 |
| Small shoal by the coral head | 20 to 40 | 6 to 10 cm | `hover` | G |

Density: about 15 per m² (R, Georgia Aquarium), up to 40 (R). An eel 1 cm thick 4 m from the eye is **8 px wide**, 4 as drawn. The small species is half that, so use the thicker one near the glass.

## 4 Logic
No neighbours, no swimming, almost no cost. Each eel has a fixed hole and four slowly changing numbers: how far out, lean, sway phase, head aim.
- **Current** (V, Ishikawa): as flow rises from 0.10 to 0.25 m/s they pull in and bend over, which cuts drag by 57%. They hide fully above 0.30 to 0.35 m/s. Use `out = clamp((0.33 − u) / 0.23, 0, 1)` and lean with the square of the speed (my fit, G).
- They face the current and turn together as the tide turns. Lunge at specks, irregularly, 2 to 10 a minute (G).
- **Fear:** sink within 0.3 s when a threat comes inside a personal distance of 0.8 to 2 m; come back slowly after 10 to 60 s, head first, boldest first (G). **The spreading wave of sinking eels is the charm of the view.**
- They close their holes round sunset (R). At night this view needs something else, or an end.
- Rare: the ray stops, fans sand and settles; two eels squabble; a shark's shadow crosses and every eel goes down.

## 5 Assets, gaps, routes
- **Garden eel: no model anywhere on Sketchfab** (V, searches empty). Generate it: tube, blunt head, big eye, small upturned mouth, long low fin, painted spots. 80% likely beyond 2.5 m, 50% at 1 m (G). Head detail could come from the conger scan `1a8ac49d6f9a4e93a486ccfb20c1bcd7` (CC0, 739k, 8K, token).
- **Ray:** *Hemitrygon akajei* `f309cd53efd544f4b22b33f0ebd2e07b` (CC0, 1.1M faces, 4K, still, token). Flat, good orange-brown; tail needs straightening (V). No blue-spotted ray exists. **Fab's "Ocean Stingray Pack"** (`ff70bf85-ab3b-4a7b-b0a7-8ee4920fa5eb`, $24.99, Unreal 4.27 to 5.9, rigged, 1,790 vertices, 4K) looks good in its own underwater pictures: a grey-green ray and a brown spotted one, live colours, straight tail (V, pictures). It needs no token and beats the scan, though its outline is coarse. It also has the best manta on sale (`open-water.md`).
- **Sand:** Poly Haven `coast_sand_01` to `_05` (V, API), CC0, no token. Ripples from code.
- **Without a token** everything can be built, if the ray is bought.

## 6 Engine
- One instanced tube. Posture is a curve worked out in the material from the four numbers, for this frame and the last. They fit the record tail planned in `engine-and-tank-optics.md`, or can borrow phase, strength and bend today.
- Ray: a new body mode, a ripple of about one to one and a half waves along the disc edge (G).
- Moving light is what fills the picture. Draw it in the sand's own material, sharper than on the reef.
- Cheapest view on the list (G). Thin upright lines swaying slowly are the classic shimmer case, so the steady-edge setting matters.

## 7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Grass in wind | Heads hold still and aim while the body bends; lunges | Track one head: still, then a dart |
| All the same height | Own size and boldness | Spread of at least 2 to 1 in a still |
| Lost against the sand | Low eye, darker water behind, real shadows | Thumbnail: eels still visible |
| Shimmering lines | Thicker eels near, higher drawing resolution | Real TV at 2.75 m |
| Eel slides out of a plain hole | Raised rim, sand grains, body never moves sideways at the hole | Close crop |
| Tiled sand | Two scales of ripple, shells, worm casts | Look for repeats along the horizon |

## 8 The one clip that decides it
**40 seconds, no sound, on the Frame TV.** 200 eels, moving light, coral head. Ten seconds of nothing but feeding. A ray glides through from the left; eels sink ahead of it and rise behind.

**Kill it if** the first ten seconds look empty, or the eels shimmer at 2.75 m. If the first ten seconds bore but the ray charms, use the colony as a corner of the reef instead.

## 9 Verdict
**Doubtful as a view of its own, never superb alone.** This note's own findings say why: eels vanish in wide photographs, it is thin by the tenth week, and night needs something else. The rule is that each view is seriously good. Quiet, funny, bright, cheap. It wins affection rather than awe. Reuses reef sand, light and visitors; adds only the eel and the ray's ripple.

## 10 The owner's questions
- **Ten seconds:** bright sand and odd little stalks. "Are those alive?"
- **Ten minutes:** they notice you can predict who hides first.
- **Tenth week:** thin. Best as an occasional daytime view.
- **Lit room:** the best of the three.
- **Second screen:** the colony continues; the sinking wave leaves one screen and arrives on the other with the ray, 6 to 10 s later.

---

# What was not checked
- Nothing was run in Unreal. Every graphics cost here is a guess.
- The upscaler test used a simple stand-in; the encode test used x265. Both need repeating on the real path.
- Utter and Denny's paper couldn't be opened; its constants come through Strong-Wright.
- The kelp run's blade drag is my choice, so sway sizes may be out by a third or more.
- Blade flutter rates, eel flight distances, event gaps and brightness targets are design choices.
- The Megascans seaweed atlases were not looked at closely.

**Scratch files,** kept until the scratch folder is cleared: `/tmp/claude-1000/s/149038344333/scratchpad/kb/proto/school.py`, `view.py`, `enc.py`, `kelp.py`; pictures `/tmp/claude-1000/s/149038344333/scratchpad/kb/proto/out/four2.png` (1,500, 3,000, 5,000 and the wave) and `/tmp/claude-1000/s/149038344333/scratchpad/kb/proto/out/cmp.png` (upscaler and encode).

# Independent check, 23 Dec 2026

**Confirmed**
- Every Sketchfab uid here matches API replies saved earlier the same day by other searches: licence, faces, texture size. I couldn't fetch them again because the site rate-limited, and I judged the pictures from saved small copies.
- No usable giant kelp model: the listed ones look as described.
- Jackson 1985, Strong-Wright 2024, Graves 1977, Tunstrøm 2013 (45% of the time, 1,245 s at longest) and Ishikawa 2022 (56.8% less drag, hiding above 0.30 to 0.35 m/s), read against the figures here. Exceptions are corrected above.
- Engine: moving splines have no previous position; the instance update is one plain loop; the thin-edge setting is off by default; offsets are capped by each material.
- Screen sums and school widths, recomputed. The kelp model re-ran and gave the same sway.

**Corrected**
- Blade positions, frond lengths and biggest blade: the formulas first given don't fit fronds of this size.
- The copying delay and burst speed were a model's inputs, marked as measurements.
- Leopard shark tail beat, swell length, the school's width against one pane.
- Fish scan verdicts: clouded eyes, open mouths. The thin-edge setting carries a risk for fish.
- Verdicts: kelp and sand flat down to doubtful. A good ray needs no token.

**Unproven**
- Any graphics cost, and the 1 to 3 ms guess for updating 5,000 fish.
- The 37% loss of glints on Unreal's own upscaler, and the encode on the real encoder and the second pass.
- That a generated frond, a recoloured garibaldi or a repainted leopard shark passes as real.
- The Python and compiled timings: read in the code, not run again.
- Figures marked R, including the 7.5 m/s wave and garden eel densities.

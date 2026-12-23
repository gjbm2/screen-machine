# `terrarium`: a zoo enclosure with a pool

Written 23 Dec 2026. Nothing here has been built or run in Unreal.

## Ten-line summary

1. **What it is:** a built zoo enclosure behind glass, dressed as an Amazon riverbank. Water fills the bottom third. Life size.
2. **Aim for one photograph:** [Grand Aquarium Saint-Malo 017](https://commons.wikimedia.org/wiki/File:Grand_aquarium_Saint-Malo_017.jpg). Plain painted side wall, planted back wall, roots going into the water, bright waterline.
3. **Cast:** an emerald tree boa coiled over the pool, two or three yellow-spotted river turtles, a loose group of silver dollars below.
4. **No zoo was found keeping exactly that boa with that turtle.** The nearest is a photo title: tree boas above, a mata mata turtle below (Lehigh Valley Zoo).
5. **What makes it a container:** two plain side walls that show depth, a visible lamp, a mist nozzle, a stained waterline on the glass. The TV's own bezel is the frame.
6. **The waterline sells it.** Anything that crosses it must break sideways and grow slightly below, as through real glass. That needs no second camera.
7. **The boa is the easy star:** it rests in a coil most of the day. We can build it ourselves, with no skeleton.
8. **The turtle is the hard one:** it needs bones, planted feet and a wet climb from water to land. No living side-necked turtle model exists; free slider scans are superb and can be reshaped.
9. **Plants are nearly solved.** Free scans cover almost everything in air; bromeliads are the weak spot.
10. **First test:** the empty box, one log through the waterline, one lamp, one drip. If that doesn't pass for a photograph, animals won't save it.

**Marks:** V = I opened the source or computed it. R = reported, link given, source not opened or only an extract seen. G = guess.
"Looked at" means I saw the listing picture or photograph, not the model in 3D.
Read with `engine-and-tank-optics.md` (tank, refraction, upscaler), `freshwater.md` (wood, leaves, tetras, Amazon water), `night-macro-deep-and-seal.md` (bones) and `gaps-and-answers.md` (sections 2, 5 and 6).

## 1. Real examples

All looked at, on Wikimedia Commons, unless marked.

| Example | What to take from it |
|---|---|
| **Saint-Malo 017** (CC BY-SA 4.0). The target | Black surround, timber sill catching light, waterline at about 45% height. Left wall is plain painted blue-grey with a visible seam. Pale trunk enters the water, roots tangle below, fish sit just under the surface |
| Saint-Malo Paludarium 01 and 02 | An Amazon exhibit. Turtles stacked on a log at the water's edge, oscars and pacu below, monstera and fern wall. The surface mirrors the plants, with a dark line at the glass |
| Vivarium, Aquarium de Guadeloupe | Dome lamps hung in view above a sculpted rock back wall; warm light |
| Terrarien-Gestaltung | One basking lamp making a warm pool of light on wood |
| Pécs Terrarium 2015 | Dark brick gallery with framed, lit windows: how a window reads from across a room |
| Zie-ZOO caiman lizards; Larzac boa | Sculpted fake trunks against a **plain pale wall**. A plain wall says "enclosure" better than a mural |
| Turtles in Berlin | Drain grille, sand, glass front: useful honest details |
| [Phoenix Zoo frog habitat](https://www.phoenixzoo.org/?p=6086) (V, read) | Built from foam and silicone, coconut fibre, a drainage layer, one centrepiece trunk, bromeliads, a pumped water feature and the zoo's misting system |
| [Zoo Atlanta](https://www.ajc.com/lifestyles/zoo-atlanta-reptile-house-nears-completion/NLFKw59Nwbuihq2lqYRJHN) (R) | Rock, roots and vines hand-sculpted in wet cement |

**Measured from Saint-Malo 017** (V, 0 to 255 brightness): land 140, water 51, left wall 114 (RGB 103, 115, 136), black surround 3. Land is about 2.8 times brighter than water. Use these as starting targets.

## 2. The enclosure

Dimensions are my design (G); the picture sizes that follow from them are computed (V) for a 1.66 x 0.93 m pane and an eye 2.75 m away.

| Part | Build it like this |
|---|---|
| Inside size | 2.0 m wide, 1.5 m deep, about 1.35 m high. The window is smaller than the room behind it, as in a zoo |
| Side walls | Each fills 11% of the picture, starting 0.56 m back. **One plain painted wall with a seam, one of sculpted rock** |
| Back wall | Sculpted roots and rock, planted, with some bare patches. Lit unevenly |
| Ceiling | Not visible at this height. Let one lamp rim and one pipe with a mist nozzle hang into view, off centre |
| Pool | Waterline one third up. 0.8 m front to back, floor sloping from the glass up to the bank. Filter outlet half hidden, one small grille |
| Bank | Cut mud and roots, leaf litter, then a planted shelf |
| Lamps | One warm basking lamp over the log; one cooler, wider plant lamp. Lamp positions are G: no source found |
| Glass | A mineral and algae line 5 to 15 mm wide at the water, a few run marks, light mist in the top corners after misting. Keep all of it faint |

**Side walls: try two widths.** Walls exactly at the pane edge fill 17.6% each and read most strongly as a box, but cost a third of the picture. The 2.0 m inside is my choice; 1.8 m gives 15%. Decide by eye on the TV.

**Meeting the bezel.** The TV's bezel is the outer frame. Inside it draw only a 40 to 60 mm deep dark return and a thin seal line where glass meets frame. A second drawn frame makes it a picture of a window (G).

**Reflections of a room on the glass: no.** The real TV already reflects the real room. A painted reflection contradicts it. Marks that sit on the glass do the job instead.

**Where the eye sits matters most.**
- The drawn eye must be above the waterline, otherwise the pool's surface is seen from below. Someone on the sofa, with the TV hung high, would truly be below it; ignore that.
- Put it about 0.15 m above the middle of the pane, straight on. The pool surface then shows as a band 69 mm tall (159 pixels at 4K) (V).
- **No sideways lean between screens** for this view (`strength` 0). Today's 0.5 would skew the box.
- A viewer standing 1 m to the side sees the back corners about 350 mm from where a real box would put them (V). That is the main reason for keeping it shallow.

## 3. Theme: three compared

| | **Amazon riverbank (recommended)** | East Asian stream | Mangrove |
|---|---|---|---|
| Star | Bright green boa on a branch over water | Pond turtles; a brown snake | Archerfish spitting at insects |
| Turtles and a snake together | Weak but real zoo precedent (below) | No evidence found | Poor fit |
| Free animals | Turtle and boa need our own work | **Best:** museum scans of turtles, snakes, frogs and fish, CC0 | Mudskipper scans superb; no archerfish |
| Look | Green against dark water; most striking | Quiet, brown, mossy | Grey mud, bare roots |
| Shared with planted tank | Most: wood, litter, tetras, water colour | Moss, some fish | Little |

**Fallback:** if the reshaped turtle or the boa fails, the East Asian stream can be built almost wholly from free scans of the right animals.
Central America (basilisk, red-eyed tree frog, sliders) is a fair fourth, but the only basilisk found is weak.

### Who would really live together

- Tree boas over a mata mata turtle: R, photo title only, [Lehigh Valley Zoo](https://www.zoochat.com/community/media/lehigh-valley-zoo-amazon-tree-boa-emerald-tree-boa-mata-mata-exhibit.452634/).
- Emerald tree boa in the same exhibit as dart frogs: R, photo title, [Toledo Zoo reptile house, 2018](https://www.zoochat.com/community/media/mar-2018-reptile-house-blue-dart-frog-emerald-tree-boa-exhibit.388359/). [Houston Zoo](https://houstonfamilymagazine.com/family-fun/south-americas-pantanal-at-the-houston-zoo/) puts both in one group of streambed habitats (V), but doesn't say they share a space.
- Caiman lizards with a basilisk and mata matas: V, [California Academy of Sciences](https://calacademy.org/phenomena/creature-closeup-caiman-lizard).
- Caiman lizards with two yellow-spotted river turtles: R, search extract, [Paignton Zoo](https://paigntonzoo.org.uk/?p=2035).
- Turtles with oscars and pacu: V, the Saint-Malo photographs.

**Must be alone or left out:** caimans (they eat the rest), caiman lizard with the boa (no evidence either way), any small mammal or bird.
**So "boa over river turtles" is plausible, not documented.** The boa stays in the branches, which is why zoos can attempt it.

## 4. The cast

| Animal | Size | What it does | Priority |
|---|---|---|---|
| **Emerald tree boa** | Can pass 2 m; use 1.5 to 1.8 m. Coil about 28 cm across, 344 pixels at 1440p | Rests by day in a coil over a level branch, head in the middle. Hunts at night, hanging head down (V, [Animal Diversity Web](https://animaldiversity.org/accounts/Corallus_caninus/)). In one filmed juvenile, hunting was mostly 22:00 to 07:00 (R, [thesis](https://repository.gatech.edu/entities/publication/9412c972-5455-4576-8b5e-a2be4f3701f8)) | Must |
| **Yellow-spotted river turtle** (2 or 3) | To 45 cm; males about 35 cm. Females up to twice male size (R, [Wikipedia](https://en.wikipedia.org/wiki/Yellow-spotted_river_turtle)) | Loves to bask, shy, dives at the first movement; adults mostly eat plants (V, [Reptiles Magazine](https://reptilesmagazine.com/?p=9082)). Folds its neck sideways | Must |
| **Silver dollars** (8 to 12) | 12 to 15 cm (G) | Loose, slow, deep-bodied fish; startle together | Must |
| Bigger tetras (20) | 4 to 6 cm (G) | Movement in the upper water, among roots | Should |
| Dart frogs (1 or 2) | About 4.5 cm: only 52 pixels at 1440p | Short hops on the bank | Later |
| Caiman lizard | 0.6 to 1.2 m | Climbs, swims, basks | A second layout, without the boa |

Skip insects except a few gnats in the lamp beam. They are near the three-pixel limit in `freshwater.md`.

**Speeds to use**
- Boa in branches: rarely over about 2% of its length a second, so 3 cm/s (R, [Wikipedia, arboreal locomotion](https://www.wikipedia.org/wiki/Arboreal)). Slower is better.
- Turtle walking: 28 to 51 mm/s, measured on painted turtles (R, Walker 1971).
- Turtle swimming: 10 to 20 cm/s cruising, faster when startled (G). No measured limb rate found.

## 5. An hour, and what keeps it alive

Reptiles mostly sit still. Don't fix that by making them busy; fix it with water, light and fish.

- **Always moving:** fish; rings from drips; light rippling from the pool onto the back wall and the underside of the branch; a leaf nodding when a drop hits it.
- **Every few seconds:** a turtle blinks, stretches its neck or shifts a foot. The boa breathes slowly.
- **Every few minutes:** a turtle surfaces for air, a tongue flick from the boa, a short burst from the fish.
- **About ten times an hour:** a turtle climbs out or slides in. This assumes three turtles basking 12 to 40 minutes with swims between (G). Real bouts vary widely: one species averaged 12 minutes in daytime (V, McKnight 2023), and in another, bouts over 20 minutes outlasted 70% of natural ones (V, [McKnight 2021](https://doi.org/10.1002/ece3.7876)).
- **Two or three times an hour:** the mist comes on for 20 to 40 seconds, then everything drips.
- **Once or twice an evening:** the boa uncoils, moves along the branch and hangs its head over the pool; a rain programme; plant food dropped in and the turtles rising to it.

**Shift the clock.** Some nocturnal houses reverse their lighting. If the enclosure's dusk falls in the owner's evening, the boa is awake when someone is watching (G).
No live prey, ever.

## 6. The waterline

This decides whether the view works.

### Refraction, with one camera
- Draw the air with the real eye. Squash everything below the waterline towards the glass by **1/1.36**. This is the shared method in `gaps-and-answers.md` section 2. Worst error 2.0 pixels at 4K (V, that note).
- **An object crossing the line is drawn twice:** an air copy cut off below the surface, a water copy cut off above it and squashed.
- The result is the real broken-stick effect (V, for something 0.6 m off centre):

| Depth behind glass | Sideways jump, 4K pixels | Bigger below by |
|---|---|---|
| 0.2 m | 23 | 1.8% |
| 0.4 m | 42 | 3.4% |
| 0.8 m | 67 | 6.3% |

- Walls jog at the waterline too. That jog is a strong sign of a real container.
- **Costs:** objects crossing the line draw twice. Shadows and bounced light fall on squashed copies, up to 210 mm out at the back of the pool (V for the distance; whether it shows is unknown). Keep pool shadows soft.

### The surface from above
- At this angle (5 to 6 degrees) water reflects **51 to 59%** (V). The band is a half mirror of the bank, with dark water showing through.
- The mirrored bank is mostly already on screen, so tracing reflections in the finished picture should work unusually well. Fall back to a small mirrored capture for what is off screen, such as the lamp.
- **The underside of the surface is never seen**, so none of the reef's work on that is needed.
- Hide nothing behind it: at the bank, use a wet dark band 1 to 3 cm wide, floating litter and a slight film.

### At the glass
- The camera's near plane lies on the glass, so the water is cut cleanly there with no extra work (V, `docs/AQUARIUM.md`).
- Water climbs the glass by up to 3.9 mm: 6 to 9 pixels at 4K (V). Draw a thin bright line above a thin dark one, following the ripples.
- Do the same, smaller, around logs, legs and shells.

### Ripples and splashes
- Python runs a small height field, about 144 x 64 points. Sent at 60 a second as 16-bit values that is 1.1 MB/s (V). Tessendorf's "iWave" is the known method, and handles objects that block and make waves (R, [paper](https://jtessen.people.clemson.edu/reports/papers_files/Interactive_Water_Surfaces.pdf)).
- That one field bends the reflection, wobbles the line at the glass and drives the rippling light. If those three disagree, it looks fake.
- Real ripple speeds (V, computed): 1.7 cm waves travel 0.23 m/s, 5 cm 0.30, 20 cm 0.56.
- Splashes, drips and rain: small sprites from the shared event list. A drop falling 0.8 m moves about 125 pixels a frame at 4K, so draw it as a streak.

## 7. Animals that walk and slither

### What we have can't carry them
- The 32-byte record holds a position, a turn and fish tail values. No legs, neck or spine.
- `aq_import.py` accepts only still meshes (V).

### Boa: a tube along a line, no skeleton
- Python keeps 64 points along the spine; the shader bends a tube round them. At 8 bytes a point: 512 bytes a tick. This is the shared strand route.
- **Resting:** a fixed coil, sagging evenly over the branch, with slow breathing. Weight must show: the lower loops hang and press together.
- **Moving:** the body follows the path the head took. All points taking roughly one path is what real snakes do in lateral undulation (V, [Jayne 2020](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7391877/)). On a bare branch use grip, stretch, grip.
- **On the ground,** if ever needed: Hu et al. 2009 gives body curvature and friction (V, [paper](https://math.nyu.edu/~shelley/papers/HNSS2009.pdf)): about two waves along the body; friction 0.11 forwards, 0.14 backwards, 0.19 sideways.
- **Contact:** keep the tube's centre one body radius from the branch surface, solved in Python. A gap or overlap shows at once at 49 pixels wide.
- **Head:** a separate detailed piece, with eye and tongue. Scales come from the material: about 4 mm, only 5 pixels at 1440p, so sheen and pattern matter more than shape.

### Turtle: bones
- Rigid shell plus head, neck in three parts, four legs of three parts, tail: 14 to 18 bones, 112 to 144 bytes a tick.
- Unreal's `PoseableMeshComponent` takes bone positions directly from our code (V). The importer needs a skeletal route; the engine's importer supports it (V, `bImportSkeletalMeshes`).
- **Walking:** one foot at a time, diagonal feet nearly paired (R, Walker 1971). Feet lock to the ground and Python solves the legs. The shoulders swing with the stride, about 35% of the front-limb arc in a related species (V, [Mayerl 2019](https://par.nsf.gov/servlets/purl/10131989)).
- **Swimming:** opposite front and back legs together (R, a conference abstract at sicb.org seen as a search extract; exact page not recorded). The body pitches slightly; the neck leads turns.
- **Don't use a bought walk loop** for the climb out. It can't meet our log.

### The hardest shot: climbing out
In one move the turtle changes from squashed to unsquashed, floating to weight-bearing, and dull to shiny. Water runs off the shell, claws hold bark, ripples spread and the log dips.
**Make it easier:** give the log a gentle ramp into the water, let the turtle pause half out, as real ones do (G), and start with sliding *in*, which takes under a second.

## 8. Assets

The owner's rule is **no purchases by default**. Prices are for reference. Sketchfab downloads need the token, which the laptop has.

### Animals

| Need | Best found | Verdict after looking |
|---|---|---|
| **Turtle body** | Red-eared slider scans, ffishAsia, **CC0**: `ce4dd87f62564d7bb3804023044b2b62` (886k faces, 4K), `8f649cf3b29a473cb5123013755886be` (1.79M), `d5c810e6f40c474f91d14a81bb141ec8` (1.39M) | Superb. Life colours, limbs out. Not rigged |
| Other turtles, CC0 | Reeves' `638f29eae79d40ddb0adaf6ebb8375cc` (1.18M); Japanese pond turtle `f9dbea5a423543a9a38dc0ec0c30a7a9` (8K); animated ones `b6377a0d28cf45349dda4945669e4ec1`, `bd7230097b51481ea0e183d4484863fa` | Superb; the animated ones are lighter |
| Turtle motion guide | Painted turtle, Digital Life, `154214dec4c14e959e975aa8d17b1578` (32k, 2 animations, **non-commercial**) | Very good swimming pose |
| **Yellow-spotted turtle** | **None.** Only a museum skeleton of a relative | Reshape a CC0 slider: smoother, greyer shell; blunter head; yellow head spots |
| **Boa skin and head** | "ANACONDA", cenkerturhan1, CC-BY, `9c0539290c554dc4b7a03885c0ef4815` (1.49M, 4K, said to be rigged) | Superb, already round a branch. Source for head shape and scales |
| Boa, second source | Hispaniolan boa, CC-BY, `2090cbe07a0d405680ebaaedfb913095` (500k, 2K) | Good |
| **Emerald tree boa** | **None** | Our own tube and material: green, white broken zigzag on the back, yellow belly. Many reference photos on Commons |
| Asian snakes, CC0 | `75cd01d43c6d47ca843327919e536cac` (8K), `da5064cb57334497949af1e787b70e77` (1.4M, 8K, nearly straight) | Excellent; for the fallback theme |
| Frogs, free | Tree frogs, CC0: `f0e348fa1b694fc5b49f990d8f1e3324`, `a9c23391171c4e1abd859b05887e00af`. Dart frog, CC-BY: `97142ccef8c74650b34e0547b2812c2b` (228k) | Good; not rigged |
| Mudskippers, CC0 | `4ec736ad122549cdbf9e9e6c80e253c9`, `3e868e81be79482c80619d93476eb663` | Superb; mangrove only |
| Caiman lizard, water dragon, archerfish | **None found** | |
| Fish | Our generator; see `freshwater.md` | Silver dollars are a simple deep disc shape (G) |

**Paid, for reference only (Fab, personal / professional price)**

| Pack | Price | Verdict |
|---|---|---|
| Red-eared slider, Makarova, `855dcd3e-0b72-4380-af0e-f7790a38dbbd` | £15.62 / £31.25 | Very good, rigged; walk loop only |
| Snakes, Zacxophone, `d6071cb7-a3f1-4d96-a6e2-348f02159da1` | £62.50 / £156.28 | Good: 3 shapes, 10 skins, 88 bones |
| Blue dart frog, Nestaeric, `8b6af871-eada-45c5-b1ec-70d49f9d9b44` | £33.59 / £50.78 | Excellent, animated |
| Red-eyed tree frog, Zerindo, `5cac8af2-59f8-4abd-9dd1-686aac350b51` | £15.62 | Excellent, 5 clips |
| Iguana, Makarova, `f22e21d6-bae5-4b43-9bd8-37b2a34f894e` | £31.25 / £62.50 | Good; the best body to turn into a caiman lizard |
| Basilisk, Radostin, `d0ddf203-3dd0-41dd-912b-648acf3ecba8` | £23.43 | Weak |

If one thing were ever worth proposing, it is the rigged slider at £15.62, and only after our own attempt.

### Plants and dressing: free, and far better than for water plants

**Poly Haven (CC0, no login), looked at:** `pachira_aquatica_01` (a true Amazon riverbank tree), `potted_plant_02` (heart-shaped leaves, excellent), `anthurium_botany_01`, `calathea_orbifolia_01`, `fern_02`, `moss_01` (excellent), `root_cluster_01`, `root_cluster_02`, `single_root`, `dead_tree_trunk_02` (**the basking log**), `rock_face_01`, `rock_moss_set_01`.

**Megascans on Fab (£0; download route in `sources.md`), looked at:**

| Item | uid |
|---|---|
| Tree philodendron leaves | `69a80972-5160-4b46-bbdd-6aee490ec179` |
| Elephant ear leaves | `71423c8b-25ae-4c33-905b-f4cf6f670546` |
| Taro | `77c77f1b-b3ee-4682-9579-91237914d15b` |
| Cat palm | `f116ca04-cb6c-43c9-a74a-0b505d71ccd2` |
| Money plant (vine) | `ace17ad9-84af-4eea-ba72-c207ab1746d7` |
| Leather fern | `9b548af1-d8f2-4287-877a-b2d9195b4140` |
| Moss clusters | `d97d55d3-4dbb-4afd-be86-b42519f8ddb0` |
| Jungle temple roots | `d30849f6-13cd-4e6f-9664-d7db13b5555f` |
| Root ledges, ready-made cut banks | `65aeab37-9ed4-43d4-9665-471c5d6be77a`, `2e39c099-b57b-4bb1-923a-f37678baf600` |

- **Monstera:** free from Studio Fjuna, Fab `21e8ab3b-9a05-4115-8cfa-5bc87b694a17`. Good.
- **Philodendron scan:** CC-BY, Sketchfab `0cbec5599bf74052a3f1efa5b2ac9a66` (909k, 4K). Dark, real and convincing; needs thinning.
- **Bromeliads:** CC-BY, Sketchfab `9b51f0469ba14330ac9dbed212fd66d6` (50k, 4K, potted; good) and `d67b5816894e4e8780e695ea0e238e01` (152k, 8K, pink, in flower; colour strong, edges ragged). Use one or two at mid depth.
- **Hanging roots and lianas:** none good enough. Generate them as strands.
- Some plants are native to Asia. Zoos mix them freely, so it isn't a fault here.

## 9. Unreal 5.9: what to use

Existence and status checked in source (V). Costs are G until measured.

| Need | Use | Fallback | Relative cost |
|---|---|---|---|
| Water surface | Our own see-through material that traces the finished picture | The engine's Single Layer Water. It was ruled out for the reef because that camera is under water; here it is in air | Medium |
| Whole-water plugins | **Don't.** Water is Experimental, Niagara Fluids is Beta | | |
| Leaves | Two-sided foliage shading, ordinary meshes, sway in the shader | Fewer, larger leaves | Medium to high: overlapping leaves are the main risk |
| Wet surfaces | One "wetness" value per object: darker, smoother; clear coat for shells | Same, without clear coat | Low |
| Mist | `LocalFogVolume`, faded in when nozzles fire | Soft sprites | Low |
| Drips, rain, splashes | Our sprites from events | | Low |
| Lamps | Shared lamp control (`gaps-and-answers.md` section 6) with real shadows | One shadowed lamp, others plain | Medium |
| Turtle | `PoseableMeshComponent` | Legs as rigid pieces hidden at the shell edge | Low for three |
| Boa | Tube in the shader | `SplineMeshComponent` pieces | Low |

Leave the full-scene fog off here. The upscaler and small-object light settings follow `freshwater.md` and `gaps-and-answers.md` section 3.

**Shared with the planted tank:** wood, roots, litter, leaf material, tetras, water colour, lamps, per-view scale and eye, rippling light. My estimate is about half (G).
**New here:** surface seen from above, drawing across the waterline, bones, the boa, wetness, mist, plants in air.

## 10. What gives a fake away

| Tell | Cure |
|---|---|
| Objects run straight through the waterline | The sideways jump in section 6, walls included |
| Water like blue glass, or a perfect mirror | Tea-coloured, floating litter, broken by small ripples |
| Even light everywhere | One warm pool of light, real dark corners, water 2.8 times darker than land |
| Plastic leaves | Light through the leaf, varied gloss, some torn, brown or spotted |
| Jungle with no edges | Plain side wall, seam, pipe, grille, stain on the glass |
| Animals sitting on top of things | Contact shadows, bark pressing into the coil, claws in place |
| Sliding feet | Locked feet; no loops |
| Snake drifting like a ribbon | Long rests, very slow moves, visible weight |
| Everything moves all the time | Stillness, with water and fish carrying the picture |
| Wet and dry look the same | Wetness that appears at the water and fades over minutes |
| Clean new set | Limescale, algae line, litter in corners, a scuffed sill |

## 11. Tests, in order

**1. The empty box (first).** Side walls, back wall, `dead_tree_trunk_02` running into the water, five plants, one lamp, a drip making rings. No animals, all assets free.
- Show it on a TV at life size beside Saint-Malo 017, matched for size, in a lit room.
- **Pass:** a person asked "what is this?" says a tank or an enclosure, and the log looks broken at the waterline.
- **Stop:** if the pool still looks like a flat strip after a few rounds, the view isn't worth its animals.

**2. The boa at rest.** Our tube, coiled on a branch, breathing. Judge against photographs.

**3. The turtle, still, then sliding in.** A CC0 slider scan first, unreshaped, to prove bones and the waterline.

**4. The climb out.** Only then reshape it into the right species.

Put this view after bones and the tank shell exist. It is the most new work for one view.

## 12. Lit room and two screens

**Lit room:** one of the better views for it. The land is bright, the darks sit low and at the edges, and the box needs no black background.

**Two screens, about 4 m apart:** two separate enclosures in the same reptile house, never one box across both. That matches the owner's rule of a tank per screen with no repeated layout.
- **A:** the boa and turtles.
- **B:** a caiman lizard layout is the honest pairing with river turtles, but has no model. Until then: turtles and fish with a bigger pool, frogs on the bank and no snake.
- Same lamp clock and the same mist programme, a few seconds apart.

## 13. Not known

- Cost on the RTX 4060, above all for leaves and the surface.
- Whether tracing the finished picture gives a steady reflection at this shallow angle.
- Whether shadows on squashed water geometry look wrong.
- Whether the anaconda's skeleton survives download.
- How well a slider can pass for a yellow-spotted turtle at 400 pixels.
- No real clip of a turtle climbing out has been studied. A film of the right family is on Commons ("Terekay-Schienenschildkröte (Tiergarten Nürnberg)"); watch it before writing any motion.

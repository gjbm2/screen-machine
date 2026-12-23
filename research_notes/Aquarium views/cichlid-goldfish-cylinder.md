# Cichlid tank, goldfish tank, bare discus tank, jellyfish cylinder

> **Read this first (checker, 23 Dec).** Written before the owner's latest list and rules (`docs/AQUARIUM_VIEWS.md`). Cichlid and goldfish are views of their own. Discus is now the second version of the planted tank, and the round tank is one option for the jellyfish view. **A tank must now visibly be a container,** so the 2.1 m tanks here, which run off the picture, and the cropped cylinder with no lid or base need new frames: see `gaps-and-answers.md` section 1.

1. All four can be built as agreed. The biggest surprise is `cichlid`: of the two reasons given for dropping it, **one is wrong (models) and the other isn't supported by the measurements (constant chasing).**
2. **Cichlid models are solvable.** I built four liveries with our own fish generator in 18 seconds of CPU time. At true on-screen size (about 140 pixels) two of them are recognisable at once, but still pickable from photographs (corrected). One good free demasoni model also exists, and a free set of ten mbuna-type fish.
3. **Cichlids probably don't chase constantly.** Scaling up rates measured in small groups, 30 fish give roughly 7 chases a minute across the whole tank, and any one fish dashes less than 1% of the time. The rest is grazing.
4. **Cichlid verdict: good, with the lowest engine risk of the four.** Pale rock, no plants, no clear flesh, bright by day.
5. **Goldfish: good** with short-finned breeds. Seven free artist-made breeds are the best fish found for any view. The charm is behaviour: mouthfuls of gravel, a wobbling turn, begging. The castle has no ready model but is an easy one to script.
6. **Bare discus: thin over an hour if nothing happens, as the reviewers said.** The best version gives it a true story that belongs to bare tanks: a pair raising fry that feed on their parents' skin, over about four weeks.
7. **Jellyfish cylinder: good, and drawable on a flat screen.** Curved acrylic makes the jellies about 1.3 times too wide at the tank's centre and 1.5 times at the back, so they swell as they drift away. Only the change of view as you walk past is lost.
8. **The wide screen is solved by a wide tank:** 1.5 m across, cropped top and bottom, in front of a wall lit by the same lamps. It fills 73% of the picture and still looks round. A narrow tank in a black room wastes more than half of it.
9. **Lamps:** a 12-minute drift from blue through violet and rose to amber, at constant lightness, moves less than one 8-bit step a second. Skip green and full rainbows.
10. Nothing here was run in Unreal, and no frame rate was measured. A Sketchfab token opens the free goldfish, demasoni and discus. Without it there are good paid ones on Fab: goldfish from £3.89, discus £7.80 (corrected).

**Marks.** **V** = VERIFIED: source, listing or picture opened, or computed here. **R** = REPORTED, second hand. **G** = GUESS or my design choice. Engine paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/`.

**Covered elsewhere, not repeated:** the shared tank (life size, refracted eye, mirrored end panes, lamp falloff, shimmer) in `engine-and-tank-optics.md` part A; goldfish fins, discus in dark Amazon water and plants in `freshwater.md`; the jellies themselves in `jellies.md`.

**Shared by the three flat tanks here:** life size, drawn eye 1.36 times further back at mid-pane, tank 2.1 m wide x 1.0 m high x 0.6 to 0.7 m deep. One pixel at 1440p is 0.65 mm at the glass (V, arithmetic).

| Fish at life size | At the glass, 1440p | 0.3 m behind it | At 4K, 0.3 m |
|---|---|---|---|
| Demasoni, 7 cm | 107 px | 100 | 150 |
| Yellow lab or zebra, 10 cm | 152 | 143 | 214 |
| Discus, 16 cm | 243 | 228 | 343 |
| Goldfish, 18 cm with tail | 274 | 257 | 385 |

(V, arithmetic for the refracted eye.)

---

# A. `cichlid`: Malawi rock tank

## A1 The picture

A slope of pale, water-rounded boulders filling the lower two thirds, with dark gaps between them. Electric blue, black-and-blue-barred and lemon-yellow fish all over it, each working its own patch, against open blue water.

- **Aim for this:** mixed mbuna over pale rounded stones (V, looked at): https://commons.wikimedia.org/wiki/File:Pseudotropheus_demason_20241123_copia.jpg , CC BY-SA 4.0.
- Yellow lab male (V): https://commons.wikimedia.org/wiki/File:Labidochromis_caeruleus_(male).jpg . Demasoni (V): https://commons.wikimedia.org/wiki/File:Pseudotropheus_demasoni_(2506668172).jpg .
- Public tank: Haus des Meeres, Vienna, 40,000 l (R, https://www.vienna.at/malawi-lake-in-vienna-house-of-the-sea-opens-40000-liter-aquarium/10472519).

## A2 Setting and composition

- **Rock, not sand, is the subject.** Boulders of 10 to 45 cm piled from the bottom front edge to 0.65 m at the back, higher on one side. Three or four dark caves big enough for a fish. A strip of pale sand at the front (G).
- **Leave the top third open** and blue, so shapes read against it.
- **Rock surface:** pale limestone-buff with a thin olive-brown film on top faces, thinner where a fish grazes (G). This stops it looking like a garden centre.
- **Light:** bright, broad, neutral to slightly cool, with soft shimmer. Mean 8-bit luma 95 to 125 (G). There are no large dark areas, so local dimming has little to do.
- **Water:** clear. A little blue at the back only.
- **Colour rule (G):** about 45% blue, 30% yellow, 15% barred dark, 10% orange. Equal amounts of everything looks like sweets.

## A3 Cast

| Fish | Count | Size | Habits | Source |
|---|---|---|---|---|
| Yellow lab, *Labidochromis caeruleus* | 9 | 8 to 10 cm | Mildest; picks at rock | Size G; look V |
| Cobalt zebra, *Maylandia callainos* | 8 | 10 to 12 cm | Territory males 0.9 to 1.24 m apart in the lake | Spacing V, Tyers 2021 |
| Demasoni, *Chindongo demasoni* | 10 | 6 to 7 cm | Quarrels most with its own kind | Size G |
| Red zebra, *M. estherae* | 4 | 10 to 12 cm | Accent colour | G |
| Pale females and juveniles, repaints of the above | 4 to 6 | 5 to 8 cm | Drift above the rock, yield to all | G |

That is about 35 fish.

- **Territory:** 0.40 ± 0.03 m2 for one group and 0.17 ± 0.02 m2 for another (V, Thumbi West Island study, *Modern Environmental Science and Engineering* 4(6), 2018). Our floor is about 1.4 m2, so **only four to eight fish own ground.** The rest live between them. Lake density can reach 7 per m2 or more (V, cited in Andries).
- **Speed:** cruise about 20 cm/s for a 10 cm fish (V, arithmetic from the Satterfield regression in the assets notes). Chase 4 to 4.5 body lengths a second, already in our code (V, `brain.py`).

## A4 Logic

**The published record.** Andries and Nelissen 1990, *Belgian Journal of Zoology* 120(2):165-193, text and charts read (V): https://biblio.naturalsciences.be/associated_publications/bjz/120-2/bjz_120_andries_165-193.pdf . Four mbuna species, groups of 3 to 6 of one species, tanks of 154 to 1,200 litres, each fish watched for 10 minutes, six times.

| Act, per fish per 10 minutes | Rate, read off bar charts (approximate) | For 30 fish (V, arithmetic) |
|---|---|---|
| Chase | 2.1 to 3.3 | about 7.5 a minute |
| Full broadside display | 0.5 to 1.6 | about 3 a minute |
| Avoid (gives way before contact) | 0.4 to 1.0 | about 2 a minute |
| Circle fight, quiver | rare | a few an hour (G) |
| Mouth fight | 0.02 to 0.06 | one about every 8 minutes |

What else it shows (V):
- A straight-line pecking order. A junior almost never attacks a senior.
- The top fish is the most active, and spends most of it on number two. Neighbours in rank clash most.
- The bottom fish receives the most.
- Colour is a signal: seniors bright with dark bars, juniors pale. It can change within a few minutes.

Other measurements:
- Territorial males in the lake received about 1.8 attacks per 10 minutes from other species, mostly chases, and more from their own colour (V, Tyers 2021, https://doi.org/10.1101/2021.04.08.439056 ). They grazed less than others.
- Rock cichlids escalate fast: a frontal attack on a mirror after 14 s, median, against 115 s for sand species (V, Baran and Streelman 2020, PMC7402082).
- In a different cichlid, a larger *and* more complex tank lowered aggression; small changes did not (R, Oldfield 2011).

**How lively without being tiring.** A 30 cm chase at 45 cm/s lasts under a second. At 7.5 a minute, a chase is in progress somewhere under 10% of the time (V arithmetic, G for the 30 cm). So "always squabbling" and "restful" are both true if:
1. **Chases are short:** 20 to 40 cm, ending at the edge of the patch, never a lap of the tank.
2. **Start at 0.6 of the measured rate,** about one every 13 s, with one dial for it. The published groups were small and of one species, so the true figure for a mixed tank is unknown.
3. **Give the slow acts the front.** Displays (2 to 5 s, fins up) and turn-aways carry the drama near the glass; most chases happen in the middle and back.
4. **Unrest comes in spells:** two or three busy minutes around one boundary, then five quiet ones (G).
5. **Only one chase at a time in the front 20 cm.**

**Uses what exists** (V): `resident` for grazing with 3 to 10 tilted bites; `HIDE` and `DIVE` for caves; the neighbour chase inside `_pick` (now a 1.2% or 12% chance).

**New: `mbuna` controller** (G for constants):
```
patch       owners: centre + radius 0.23 to 0.36 m (= 0.17 to 0.40 m2); others none
start       rate_i = 0.43/min * dial * w(rank_i)      all acts together; w = 2.5 for the top fish, falling to 0.3; mean 1
target      weight = exp(-d/0.25 m) * (2 if same colour) * (2 if next in rank); never a senior
ladder      junior yields 17% | display 23% | chase 58% | circle or mouth fight 2%   (the measured shares)
result      loser: rank score down, colour paler over 2 to 5 min; winner the opposite
rank swap   allowed, a few a week
```

**Rare events:** a mouth fight, jaws locked, 5 to 15 s. A female with a full throat (mbuna carry eggs in the mouth; general knowledge) sheltering in a cave for three weeks, then a dozen fry among the front stones. A fish carrying sand out of its cave in mouthfuls. All G in timing.

**An hour:** one boundary dispute, then settled. **A day:** 20-minute dawn; most quarrels in the morning (G); at dusk the fish go down into the rock and the top empties. **Weeks:** the top fish is deposed; the fry grow.

## A5 Assets, gaps, routes

| Asset | Source, licence | Detail | Verdict |
|---|---|---|---|
| **Scripted mbuna** (my test) | `aquarium/scene/assets_fish*.py`; outlines traced from two Commons photos (CC BY-SA 3.0, CC BY 2.0) | 13,500 faces, 1024 textures, four liveries, 1 MB each | See below. **Use** |
| Pseudotropheus Demasoni fish | Sketchfab f7f3facad8514167b410be9d60b4d596, CC-BY, **token** | 2,174 faces, 2048, 1 animation (V) | Very good in its picture. Use, or copy its skin |
| **Cichlid SET** | Fab 32816df4-88ff-4069-892b-9fc1cde6f815, Evsed, free, CC-BY (V) | Ten fish, GLB; marked AI-made; no rig stated | Larger picture found: blue, barred, yellow and black-and-white mbuna types, good at small size. **Try it beside our own** |
| Yellow lab | Fab 44c7579b-5500-4590-afba-e589e6bdd7a4, £3.89 | 26,448 triangles, 4K, static, AI-made | Fallback |
| Pindani Cichlid Lowpoly | Fab 24705e49-dcef-47b1-b6f9-fe52309163da, Evsed, free, CC-BY (V) | Low-poly, AI-made | Shape reference |
| Cichlid (JHigh) | Sketchfab 1fdeea9e..., untextured (V) | | No |
| Rounded Cobble; Icelandic Porous Rocks | Fab Megascans b10d4cdf-4438-4309-bb60-23685512cb98; 559ccca3-e4ac-4fbc-8612-4c8ad977cad7, free, no token | One scan each, static | **Not the right shapes** (corrected). The cobble is a single speckled brown-grey stone, listed at 9 cm long. The other is dark, angular, pitted lava. Rounded pale boulders have to be found or made |

**The test** (V: built, rendered on the CPU, looked at; pictures in `/tmp/claude-1000/s/149038344333/scratchpad/cgc/mb1.png` and `truesize.png`, temporary). Yellow lab and demasoni are recognisable at once.
- **At 140 px, beside photos at the same size, both are recognisable and promising, not yet convincing** (corrected). I could pick them out at once: a flat grey-blue patch where the side fin is, and fins under the belly like sticks.
- **Enlarged to 600 px they look like toys.** Faults: scales too big and shiny, snout too pointed (mbuna are blunt), bars too hard-edged, pelvic fins like wire, chest too smooth.
- All of those are edits to an outline or a painting step. No new method is needed.
- **Odds of reaching the bar at normal viewing distance: good, not proven.** At 1 m from the screen: even (G).
- Not tested: the turning body, or the fish under Unreal's light.

**Gap:** no scanned cichlid exists in the large free Japanese scan set, ffishAsia (V, searched).

## A6 Engine

| Need | In 5.9? | We write | Cost |
|---|---|---|---|
| 35 instanced fish | Yes, ours | Four or five species entries | About 0.5 M triangles; far below the reef (G) |
| Colour that follows status | Per-instance data | "Bar darkness", 8 bits, in the record's 16 spare bits; the skin blends two paintings | Tiny |
| Rock pile | Nanite, in use | Offline settling script; collision field with real caves | Low |
| Tank mirrors, lamp, shimmer | See `engine-and-tank-optics.md` A | Shared tank work | Shared |

Leave volumetric fog off. **What 32 bytes can't say:** colour state, raised fins, open mouth. Two 8-bit numbers in the spare bits (colour, fins up) are enough. The mouth is under 10 px; skip it.

## A7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Every fish the same size and shade | Size spread of 25%, status colour, a few pale females | Still beside the reference |
| Chases that look like tag or a swarm | Rates and ladder above | Log one hour: chases per fish within 0.5 to 1.5 of target; no chase over 60 cm |
| Fish hovering in mid-water with nothing to do | 60 to 70% within 10 cm of rock (G) | Histogram of distance to rock |
| Rocks floating or passing through each other | Physics settling; contact shadow | Look at 10 contacts |
| Clean new rocks | Algae film, grazed patches | Still |
| Plastic scales | Smaller, lower relief; roughness about 0.45 | Fish at 300 px beside a photo |

## A8 First spike

The rock pile, one lamp, 6 labs, 6 demasoni and 4 zebras with the new controller. No plants. Watch ten minutes on a TV. This doubles as `freshwater.md` Step 0, the shared-tank test, which names the same rocks; they need replacing (A5).

**Kills it:** after two rounds on the fish, a fresh viewer at 2.75 m still says "game". Or, at 0.6 of the measured rate, somebody trying to read in the room asks for it to be turned off.

## A9 Verdict

| As agreed | As recommended (drop) |
|---|---|
| **Good.** Superb needs the fish to hold at 1 m, which is unproven | The recommendation rested on "no usable models" and "constant chasing". The first looks wrong, though no fish has moved yet; the second isn't what the measurements show |

**My recommendation: keep it, and build it as the first tank.** The shared tank needs a bare-rock test anyway, and this turns that test into a finished view with the fewest unknowns. It is not as beautiful as the Amazon tank could be.

## A10 What is noticed

- **Ten seconds:** colour, more than from any view but the reef.
- **Ten minutes:** they own places. You can tell which one is boss.
- **Tenth week:** a different boss, and fry that have grown. Without rank and memory it is wallpaper by week three (G).
- **Lit room:** yes, one of the best on the list.
- **Second screen:** another rock tank with another community, for example blue on one and yellow on the other. Never fish crossing between them.

---

# B. `goldfish`: its own tank

## B1 The picture

Three to six fat, short-bodied fish, orange, white and black, over pale gravel with round stones, a few simple plants and a small sunken ruin with a fish coming out of its arch. Slightly comic, warmly lit.

- **Aim for this:** a calico and an orange-and-white ryukin over pale gravel, dark red stones, one grassy plant (V, looked at): https://commons.wikimedia.org/wiki/File:Ryukin_pair.jpg , CC BY-SA 4.0. Replace its black back with mid blue-grey.
- Red-cap orandas (V): https://commons.wikimedia.org/wiki/File:RedCapOrandasPairRodsan18a.jpg . Red oranda with black fins over white gravel (V): https://commons.wikimedia.org/wiki/File:Red_oranda_with_black_fins.jpg . Ryukin side view (V): https://commons.wikimedia.org/wiki/File:Yatomi_Goldfish_Ryukin_ac.jpg .
- The grand version: Tokyo's Art Aquarium, thousands of goldfish under coloured light (R, https://www.timeout.com/tokyo/art/art-aquarium-museum ). A different mood; useful only as proof that goldfish can be glamorous.

## B2 Setting and composition

- **Floor:** cream to buff gravel, 3 to 5 mm grains, 5 to 8 px each at the glass (V, arithmetic). It is the largest surface in the picture and must be real geometry near the front. Bank it up to 20 cm at the back.
- **Stones:** five to seven, smooth, dark, 6 to 20 cm.
- **Plants:** two or three clumps of broad, tough leaves or ribbon grass. Goldfish eat soft ones, so few plants is also true. How to make them: `freshwater.md` 5.
- **Castle:** one, 20 to 25 cm, a third buried and off-centre, leaning slightly, paint worn, algae in the crevices. Not a hero. It is there for a fish to swim through.
- **Air stone:** one thin bubble column in a back corner. This is the one view where it belongs.
- **Light:** warm-neutral, one broad lamp. Back pane mid blue-grey, mean luma 90 to 115 (G).
- **Real minimums:** at least 50 litres, tank length at least four body lengths, about half with cover, no strong flow for fancy breeds, two or more fish (R, RSPCA Australia). Ours far exceeds them, so it looks generous, not sad.

## B3 Cast: one of each, like a comic troupe

| Breed | Looks | Character to give it (G) | Fins |
|---|---|---|---|
| **Ryukin**, orange and white | High hump, deep belly | The greedy one, first to food | Short to medium |
| **Red-cap oranda**, white with red wen | Raspberry cap | Slow, stately, always in the middle | Medium |
| **Pearlscale** | Golf ball with a tail | Wobbles, tips nose-down, paddles hard to go nowhere | Short |
| **Black moor** | Telescope eyes, velvet black | Short-sighted; bumps into things, arrives late | Long: wait for the fin test |
| **Comet**, slim | Fast, plain | Avoid here: it out-competes fancy breeds | Medium |
| Tosakin, veiltail | Trailing skirts | Only after the fin test | Long |

- **Size:** bodies 9 to 13 cm, 14 to 20 cm with tail (G). **Count:** four to six. More loses the personalities.
- **Motion:** fancy breeds beat the tail faster with shorter strides than common ones at the same speed, and tire sooner (R, Blake and Li, University of British Columbia). Cruise 3 to 6 cm/s; young common goldfish measured 3.4 cm/s forward and 2.2 cm/s coasting (R, *Fishes* 9:365).
- **Foraging, measured:** goldfish search the bottom even when nothing can be moved, and longest on 1.5 mm sand. Better ground gives more bouts, not longer ones. No difference between coarse sand and fine gravel (V, abstract, Smith and Gray 2011, *Animal Welfare* 20:311-319).
- **Gravel mouthfuls:** a pad in the roof of the mouth sorts food from grit (R, https://scholarworks.wm.edu/aspubs/1038 and related abstracts). Large grit is spat out forwards (R, Callan and Sanderson 2003, on carp).
- **Gap:** I found no published time budget for fancy goldfish. The shares below are guesses.

## B4 Logic

**Exists** (V, `brain.py`): `resident`, which already potters in short bouts and feeds, `hover`, the beat-then-coast tail, and avoidance.

**New, `goldfish` controller (G):**

| State | Share | Detail |
|---|---|---|
| Browse the gravel | 45% | Body tilted 25 to 45 degrees nose-down; 2 to 6 pecks; shuffle on; bouts 5 to 20 s |
| Chew and spit | part of that | After one peck in four: hold level 1 to 3 s, then spit 5 to 15 grains |
| Cruise | 25% | Slow, along the glass, unequal kicks |
| Hang | 15% | Near still, tail drooping, small pectoral strokes, drifting 1 to 2 cm |
| Look out | 10% | Nose to the front glass |
| Follow another | 5% | A loose line of two or three |

- **Wobble is the charm.** Round bodies roll 3 to 8 degrees and overshoot a turn before righting: a lightly damped spring at 0.7 to 1 Hz, stronger in the pearlscale (G).
- **Spat grains:** send them as a tiny "grain" species in the existing record: 20 instances that arc, sink at about 0.2 m/s and stop. No new engine work (V that the record can carry it; G for the look).
- **Bumping:** two fish browsing the same spot push shoulders; one gives way. No real aggression.

**Rare events:** a fish goes through the castle arch, about twice an hour, and one is slightly too fat and backs out once a week. A grain gets stuck and is coughed out. A plant is uprooted, floats for a day, and is back tomorrow. Feeding twice a day: everyone rushes up, then twenty minutes of searching.

**An hour:** a bottom patch gets worked over, leaving small pits. **A day:** warm lamp up and down; fish rest low at night, colours a little paler (G). **Weeks:** pits and heaps shift; algae grows on the castle and is scrubbed; a young fish turns from bronze to orange, as young goldfish do (G).

## B5 Assets, gaps, routes

| Asset | Source, licence | Faces, rig | Verdict |
|---|---|---|---|
| Ryukin | Sketchfab df9a7c57c2b34d5a818f360e679b576a, CC-BY, **token** | 6,906, rigged, 1 clip | Very good. **First** |
| Redcap oranda | e530fd4c7f264088ad8dce405349f88e, same | 11,502 | Very good |
| Pearlscale | 060ee37fb02c4bccb4f853a2b7f3a864, same | 31,952 (two fish) | Very good; the funniest |
| Broadtail moor | e8f3238186914ce5bee41f5518a4b6ff, same | 6,178 | Very good; long fins |
| Comet, jikin, tosakin, veiltail | uids in `freshwater.md` | 10,916 to 19,560 | Very good; later |
| "Common goldfish" scan (a wild carp, per `freshwater.md`) | ffishAsia 0f6de63d38c1410983b5a6a5c43fb8ea, CC0, token | 337,248, 8192, static | Best skin reference |
| Ranchu | Fab 0534d163-9af0-40c4-b5cf-df202d330856, £13.27 | AI-made; no rig or clips claimed | Avoid (corrected) |
| **Goldfish_Variety 1** | Fab 949b8d92-5a3f-46a2-be0e-341497ea4e28, £23.43, no token | FBX, 4K, 6 clips | Very good. **First choice without a token** |
| Goldfish Collection Pack | Fab d34e51f1-9e29-4f64-928e-c1e2a8895e7b, £46.87 | 5 breeds, 36 animations, Unreal only | Very good |
| Ranchu, rigged; spotted ranchu | Fab c2401827-0392-4511-8ba2-5f5c59e87ddc; f760822e-5b20-4667-b9e8-ce5c757342d6, £3.89 each | FBX, rigged | Good. Cheapest test fish |
| Oranda | Fab da145510-4b44-45cf-b21d-baac8d515f1e, £14.05 | 2,112 faces, animated | Good at distance |
| **Chinese Bridge Ornament** | Sketchfab b254f3156a4d45fb841faf6c277719ce, CC-BY, **token** | 820,428, 1 texture, static scan | A real worn tank ornament, bridge and pagoda. Convincing; the best alternative to a castle |
| "fish tank ornament" | ad49954c674b42358b3069f54e1d677f, CC-BY | 159,248 | A diver's-helmet ornament with a hole and bits of coral (corrected). Not a castle, but a fair comic stand-in |

(All V as listings and pictures, except where stated.)

- **Castle: no good asset** (V: "aquarium castle" on Sketchfab returned one result, a carp). **Route:** script it: two round towers, a wall and an arch, softened edges, stamped brick, cast seam, worn paint, algae. Real ones are crude painted castings, so scripted geometry suits it. Odds good (G).
- **Gravel:** make six pebble shapes by script (the Rounded Cobble scan is one stone, so it gives one shape) at 3 to 5 mm in the front 25 cm, about 30,000 grains, and a normal-mapped texture behind. Odds good (G).
- **Without the token** this view still has at least four good paid routes, above (corrected). Our generator is unproven on egg-shaped bodies and double tails.

## B6 Engine

| Need | In 5.9? | We write | Cost, fallback |
|---|---|---|---|
| Medium fins that lag | Per-instance data | Two extra shape numbers a fin, per `freshwater.md` | Tiny |
| Long fins | Strand texture | As jellyfish arms | Skip the long-finned breeds |
| Clear fins crossing the body | Sorted instances, see `engine-and-tank-optics.md` B | Order the fins; or dithered cut-out fins | Watch overdraw at 260 px |
| Real gravel | Nanite instancing | Scatter script | Fallback: texture only |
| Bubble column | Shader cards, as the reef's snow | Small | Under 0.3 ms (G) |

**What 32 bytes can't say:** fin lag, and roll separate from heading is already in the rotation, so the wobble is free. Puffed mouth: 8 spare bits, worth it here because the chewing is the joke and the head is about 80 px.

## B7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Fins like board or cloth | `freshwater.md`, Goldfish | Side by side with film |
| Fish glides like a submarine | Fast little tail beats, wobble, uneven speed | Plot speed: it must stutter |
| Gravel looks printed | Real grains in front, grains that move when touched | Still at 1 m |
| Castle looks new, or like a game prop | A third buried, algae, faded paint | Fresh viewer: "is that a toy?" is right, "is that a game?" is wrong |
| Cartoon behaviour | Every joke must be something goldfish do | Drop anything not seen on film |

## B8 First spike

One ryukin and one pearlscale on 40 cm of real gravel. Browse, chew, spit, turn, hang. Two minutes beside film of real fish.

**Kills it:** the browse-and-spit doesn't raise a smile, or the turning fish reads as a rigid toy after two rounds. If only the fins fail, use the ranchu and pearlscale, which hardly have any.

## B9 Verdict

| As agreed: own tank, gravel, plants, castle | As recommended: decide on one test, does a trailing fin move like the real thing |
|---|---|
| **Good,** with short-finned breeds first. The castle is worth having: small, worn and useful | The fin test decides only moor, tosakin and veiltail. It shouldn't decide the whole view |

As a second dressing of the planted tank it would lose the pale gravel and the humour, which are the point of it. The tank itself is shared either way.

## B10 What is noticed

- **Ten seconds:** big orange fish, faces, a castle.
- **Ten minutes:** each has a character. You wait for the fat one to try the arch.
- **Tenth week:** people have named them. This is the only view of the four likely to manage that (G).
- **Lit room:** yes, strong orange on pale ground.
- **Second screen:** a second tank with other breeds and no castle. Two castles kill the joke.

---

# C. `discus`: tall and bare

## C1 The picture

Five to seven dinner-plate fish hanging almost still in a plain tank, side-on, turning together like slow coins, on a dark but not black back that fades from slate at the top to brown-grey below.

- **Aim for this:** one gold-and-red discus against a dark, nearly bare back (V, looked at): https://commons.wikimedia.org/wiki/File:Symphysodon_sp._01.jpg , CC BY-SA 4.0. Ignore its root and leaf.
- Skins (V): red-turquoise https://commons.wikimedia.org/wiki/File:Discus_(Symphysodon_aequifasciatus)_red_hybrid_(13533123013).jpg ; orange https://commons.wikimedia.org/wiki/File:Symphysodon_aequifasciatus_-_Karlsruhe_Zoo_04.jpg .
- I found no good photograph of a whole bare display tank to copy.

## C2 Setting and composition

- **"Tall" comes free.** The picture is 0.93 m high at life size, much taller than a normal discus tank. Keep the fish in the middle band with clear water above and below.
- **Bare means:** a thin layer of pale sand or a bare glass floor, and at most one object: a slate, or the clay cone breeders use.
- **A bare glass floor is an asset:** it mirrors the fish from below (R, a hobby forum notes the shimmer). It needs the mirrored-strip method turned on its side.
- **Not black.** A black back is the worst case for a screen that dims in zones, and keepers report that dark surroundings make discus darken and "pepper" (R, https://www.monsterfishkeepers.com/forums/threads/discus-background.277178 and others). Use a graded slate, luma 35 at the bottom to 70 at the top (G), with fine grain against banding.
- **Light:** one soft lamp above and slightly in front, so each fish has a bright back and a shaded belly. A slow brightening and fading over 5 to 10 minutes, as if from a passing cloud, gives the plain ground some life (G).

## C3 Cast

| Fish | Count | Size | Notes |
|---|---|---|---|
| Discus, mixed or one strain | 5 to 7 | 14 to 18 cm total; FishBase maximum 20 cm, 12.3 cm standard length (V) | At least five; the order settles as they mature (R) |
| **or** angelfish, *Pterophyllum* | 6 to 9 | 10 to 13 cm long, up to 20 cm tall (G) | The better fit for "tall". Never with discus |
| Discus fry, in season | 80 to 150 | 5 mm growing to 15 mm (G): 8 to 23 px | Cloud on the parent's side |

One strain in two or three close shades looks far more expensive than ten skins at once (G). No measured discus swimming speeds were found; use 0.3 to 0.5 body lengths a second (G; angelfish row at about 0.5, R, Blake 1979).

## C4 Logic

Pectoral rowing, on-the-spot turns, pecking order without chases and stress bars are all specified in `freshwater.md` 4. With nothing else in the tank they must be better here than there. Additions:

1. **Spacing is the composition.** Keep neighbours 0.8 to 1.5 body lengths apart, headings loosely shared, and never two fish exactly overlapping for over 3 s (G).
2. **The slow turn.** Every 2 to 5 minutes one fish turns and the turn passes through the group over 5 to 10 s (G).
3. **The family.** This is the reason to have a *bare* tank at all, since breeders use them:

| Time | What happens | Source |
|---|---|---|
| Days 1 to 3 | A pair cleans the cone; the others are gone | G |
| Eggs, then 3 days after hatching | The young stay on the cone until all can swim | V, https://www.eurekalert.org/news-releases/649306 |
| Next 2 weeks | They leave together and feed on the parents' skin, up to 10 minutes on one parent, which then **flicks the shoal across to the other** | V, same |
| Over that time | Young bite more; parents swap more often | V, abstract, Buckley 2010, *J. Exp. Biol.* 213:3787 |
| Week 3 | Parents leave for short spells | V |
| Week 4 | Parents mostly away; the young forage | V |

Then the adult group returns. One season every two to three months (G).

**Fry model:** each fry holds a point on the parent's flank with 1 to 2 cm of jitter and darts in to nip. On the flick, points move to the other parent one by one over 2 to 4 s (G).

**Rare events otherwise:** a jet blown at the sand; a fin-spread stand-off; feeding. **An hour:** few changes; honest limit. **A day:** lamp up slowly, bars showing at dawn and fading with calm.

## C5 Assets, gaps, routes

| Asset | Source, licence, price | Detail | Verdict |
|---|---|---|---|
| **Discus 10 Fish** | Fab e8e4e6dd-372f-439e-bb57-b86e9398f249, £7.80 personal | 10 skins, 4K, rigged, 21 clips (V) | Good. **Buy** |
| Discus symphysodon | Sketchfab f623d69769b249a2b55025c000c97499, CC-BY, token | 8,033 faces, 4096, static (V) | Best free one, excellent turquoise |
| Discus 3 | e284e187712e4e00b001ce773398ad51, CC-BY, token | 3,498, 1 clip (V) | Good, soft close up |
| Discus_1 | 07ca0c407dc54be5a449b84eafa8977e, CC-BY, token | 3,092 (V) | Brown wild form; a fair second |
| Freshwater Angelfish | 37475fc6c8904b6bbf7e27617bd851b8, Sketchfab "Free Standard" licence, token | 8,568, 3 clips (V) | Good shape, white and orange |

- **Close-up is the risk.** At 228 to 343 px, with nothing else to look at, the skin must have moving iridescence, a clear fin edge and a live eye. Plan on writing the skin shader even with the bought pack. Odds good (G).
- **Fry:** a 200-face sliver from our generator. Easy.
- **Cone:** script it.

## C6 Engine

- Shared tank, one lamp, no plants: the cheapest view on the list (G).
- Iridescence: a colour shift with viewing angle in the skin material. Substrate is off and not needed.
- **Dark smooth back is the real engine question:** grain added after tone mapping, before the 8-bit encode; see the dark-gradient test in `engine-and-tank-optics.md` part D.
- Independent left and right fins during a turn: derive in the shader from turn rate. **32 bytes can't say** bars or fin spread; the spare 16 bits can.
- Fry: 150 ordinary records. Trivial.

## C7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Screensaver: discs sliding on a gradient | Visible rowing, tiny corrections, unequal pauses | Two minutes on one fish |
| Coins with no thickness | True 2.5 cm body, soft shading across it | One 90-degree turn |
| Bands or blocks in the back | Lift the luma, grain | 60 s of real encode on the TV |
| Stuck-on look, no water | Drifting specks, soft shimmer on backs, floor reflection | Still |

## C8 First spike

Three discus from the £7.80 pack and the graded back, 60 seconds through the real encoder to a real TV: hang, row, one turn passed through the group.

**Kills it:** banding or zone pumping after two attempts, or a viewer who says "screensaver". Fall back to the Amazon dressing with the same fish.

## C9 Verdict

| As agreed: bare | As recommended: dressing of the planted tank, dark Amazon water |
|---|---|
| **Fair** as a still-life mood over an hour; **good** with the fry season and a floor reflection. Not superb | **Better.** `freshwater.md` rates it potentially superb. Roots and leaves give depth, hiding places and scale |

The fish, motion and shader are the same work. So build the Amazon tank first, then offer bare as a second setting of it: about one day's extra scene work (G), plus the fry. If the owner wants only one, take Amazon.

## C10 What is noticed

- **Ten seconds:** elegance; one strong shape.
- **Ten minutes:** calm, then a little empty, unless the young are out.
- **Tenth week:** with the family season, the strongest slow story of these four. Without it, forgotten.
- **Lit room:** weakest of the four. Better in the evening.
- **Second screen:** the same plain tank with two fish, or the breeding pair while the group stays on the first.

---

# D. `jelly-cylinder`: round tank, slowly changing lamps

## D1 The picture

The middle of a big round tank, its two bright acrylic edges just inside the picture, 25 to 35 moon jellies rising and sinking through it, everything one colour that is no longer quite the colour it was.

- **Aim for this** (V, looked at): blue cylinder with about eight moon jellies, https://www.flickr.com/photos/21397669@N02/7785778348 (CC BY-SA). Moon jellies under orange light, California Academy: https://www.flickr.com/photos/30674850@N00/5182853289 (CC BY-NC-SA, look only).
- Built example: Aquarium Inbursa, Mexico City, 7.5 ft jelly cylinder with changing light (R, https://www.reynoldspolymer.com/projects/aquarium-inbursa/ ). A cylinder is a recognised jelly enclosure giving a view all round (V, AZA jelly care manual).
- My sketch of four compositions: `/tmp/claude-1000/s/149038344333/scratchpad/cgc/cylpic.png` (temporary, CPU, true refraction, stand-in jellies).

## D2 Setting and composition

| Layout | Screen filled | Verdict (V, sketched and looked at) |
|---|---|---|
| 0.9 m tank, black room | 47% | Reads as a lava lamp, but over half is black: worst for zone dimming |
| 0.9 m tank, wall lit by the lamps | 47% + glow | Much better; warm in the room |
| **1.5 m tank, cropped top and bottom, lit wall** | **73%** | Still plainly round. **Use this** |
| Flat window | 100% | Fullest, no longer a cylinder |

- **Dimensions:** inside radius 0.72 m, wall about 40 mm (G), axis 0.8 m behind the screen plane (G). Eye at mid-pane.
- **The edges sell the roundness:** a bright, thin vertical line each side with a darker band inside it. No fittings, lid or base in frame.
- **The wall behind** is plain, washed from below in the lamp's colour at about a third of the tank's brightness (G). Seen through the tank, anything more than about 2.6 m behind the axis (3.5 to 3.7 radii) appears reversed left to right (corrected; two radii is only true for a very distant eye). A plain wall nearer than that is safe.

**What curved acrylic does** (V, computed by tracing rays through acrylic 1.49 and water 1.34, eye 2.9 m, radius 0.45 m; 0.6 and 1.2 m radii similar):

| Jelly's place | Looks wider by | Looks taller by |
|---|---|---|
| Near the front (0.8 radius) | 1.08 | about 1.0 |
| Halfway to the front | 1.17 | |
| On the axis | **1.34** | 1.04 |
| Halfway back | 1.52 | |
| Near the back (0.8 radius) | **1.64**, up to 1.84 off-centre | 1.08 |

- The water seems to fill the tank to its outer edge; the thick wall disappears.
- **Jellies widen as they drift back** and squeeze as they come forward. That slow swelling is the lava-lamp quality, and it is real.
- Near the rear sides animals appear twice or not at all. In front of the axis nothing doubles. Keep animals within 0.75 of the radius and the problem is nearly gone.

**What a flat screen loses:** the picture is right from one spot. Walk past, and a real cylinder's contents would slide and stretch; ours won't. From the sofa nothing is missing except stereo depth. This is a limit of every view on the list, but a round tank invites walking round it, so it costs more here.

## D3 Cast

| Animal | Count | Size | Speed | Source |
|---|---|---|---|---|
| Moon jelly, *Aurelia* | 25 to 35 | Bells 10 to 25 cm, mixed | Pulse 0.24 ± 0.11 Hz when mature | `jellies.md` |

Nothing else belongs in the tank. Home cylinders of 20 x 10 in. hold four to six (R, Jellyfish Art).

## D4 Logic

- **Animals:** the moon jelly controller in `jellies.md`.
- **New, flow for a round tank (G):** gentle rise up the middle, spreading below the surface, sinking at the wall, 40 to 90 s a turn, plus a slow swirl of one turn in 3 to 5 minutes. Add a soft push inwards from 0.75 radius.
- **New, lamps.** Move the colour at **constant perceived lightness** so the room never flashes or dims. In OKLCH, lightness 0.45, colourfulness 0.10:

| Hue | At colourfulness up to 0.15, 8-bit RGB (V, computed) |
|---|---|
| Blue 264 | 40, 78, 167 |
| Violet 295 | 94, 61, 158 |
| Magenta 330 | 128, 45, 124 |
| Rose 10 | 149, 35, 66 |
| Amber 55 | 131, 65, 0 (limit 0.11) |

| Blue to amber and back in | Fastest change, 8-bit steps a second (V, computed) |
|---|---|
| 4 min | 2.0 |
| 8 min | 1.0 |
| **12 min** | **0.65** |
| 20 min | 0.39 |

Average brightness stays between 75 and 82 out of 255 throughout (V, computed).
- **Rules (G):** linger on blue and violet for two thirds of the time. Never through green, which makes jellies look ill. Bottom lamp trails the top by 60 to 90 s, so two neighbouring colours are always present; this is what separates it from a cheap colour-cycling lamp. Vary the period between 9 and 20 minutes.
- **Rare events:** once or twice an evening the lamps settle to near white for two minutes, and the jellies turn silver. An hourly slow surge gathers all the animals high, then lets them sink.
- **An hour:** four or five colour journeys, none the same. **A day:** pale blue morning, richer after dusk, one dim colour late. **Weeks:** very little; bells grow and are replaced.

## D5 Assets, gaps, routes

- **Jellies:** scripted; `jellies.md`. Paid ones exist on Fab (corrected): Nestaeric 76399bae-fef8-4d38-8f90-6867da2d0c67, £28.12, good but a little crystalline; Nesterov 5365116e-c57f-4244-9a06-4b4e76bf9cf6, $27.99, 6 animations. Useful as a yardstick; whether they overlap cleanly is unproven. Sketchfab 3d911c511f2744ec9bfb99d46d2d6e14 is glassy and stylised (V).
- **Tank, wall, lamps:** scripted tube and plane. Nothing to buy.
- **Gap:** no reference film of a large cylinder was studied. The flow above is a guess.

## D6 Engine

**Don't use the engine's refraction.** It bends a finished picture on screen, so it softens, misses what is off-screen and gives wrong motion. Unreal's own notes call its index-of-refraction mode a poor fit for large surfaces such as water (V, `Source/Runtime/Engine/Classes/Engine/EngineTypes.h`).

**Instead, bake the bend into the animals.** The eye never moves, so every point in the water has one apparent position.
1. Python traces the tank once and writes a small table: true place to apparent place.
2. The vertex shader moves each vertex there (World Position Offset).
3. The previous frame's version of the same move gives exact motion for the upscaler.

Unreal has both hooks: `GetMaterialWorldPositionOffset` and `GetMaterialPreviousWorldPositionOffset` (V, `Shaders/Private/MaterialTemplate.ush:4014, 4036`), and our fish already use the pair (V, `aq_materials.py:77`). Result: sharp edges, no extra pass, almost no cost (G).

- **Height error:** the table for level rays is about 3 px out at the picture's corners. A third table axis fixes it (V, computed).
- **Lighting:** offset vertices would be lit in the wrong place. Light the jellies from their true position in our own material, and turn off their shadows.
- **Can't do:** double images at the rear sides. Hidden by keeping animals inside 0.75 radius.
- **This replaces** the 1.36 eye used for flat tanks. Use the real eye here.

| Need | In 5.9? | We write | Fallback |
|---|---|---|---|
| Clear bells, overlapping | Sorted instances | Sort inside the engine plug-in; the order Python sends isn't enough (corrected, `engine-and-tank-optics.md`) | Engine's order-independent mode; slower, coarser colour |
| Live lamp colour | Material parameter collection, in use | Two colours, top and bottom | None needed |
| Acrylic edges | Ordinary mesh | Painted rim, tinted by the lamps | |

**Video:** the link carries colour at half resolution, so thin red or magenta edges soften more than blue ones (V for 4:2:0; G for how visible). Keep detail in brightness. **32 bytes can't say** bell squeeze and lag; the record tail in `engine-and-tank-optics.md` C4 can.

## D7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Flat picture with two lines drawn on it | True widening front to back | One jelly crossing front to back: width ratio 1.4 or more |
| Bells look squashed, "wrong shape" | Same effect, but keep the nearest few in front of the axis, where it is small | Fresh viewer |
| Cheap mood lamp | Constant lightness, no green, two colours at once | Log average brightness: within 5% |
| Bands in the wall glow | Grain, luma above 40 | On the TV |
| Jelly pops or tears at the rear side | 0.75 rule | Count over an hour: none |

## D8 First spike

1. **One day, no jellies:** a 10 cm grid of dots in the tank, drawn through the table and compared with the ray trace. Pass: within 4 px.
2. **Then** eight moon jellies, the lit wall and one 12-minute colour drift, on the TV.

**Kills it:** the widening reads as a stretched picture and not as glass, for two viewers out of three, after the edges have been worked on. Or moon jellies fail their own translucency test in `jellies.md`; then no jelly tank of this kind works, round or flat.

## D9 Verdict

| As agreed: moon jellies, round tank, changing lamps | As recommended: flat window on lit blue |
|---|---|
| **Good.** A distinct object with real optical character. Harder than flat: thin animals *and* new optics | **Fuller and safer,** and `jellies.md` rates it potentially superb with sea nettles |

Two of the reviewers' objections, tested:
- **"A round tank wastes a wide screen."** True of a narrow tank; a 1.5 m tank fills 73% and the lit wall uses the rest.
- **"A flat screen can't show curved glass."** It can, from the sofa. It can't follow you as you walk.

The two are different rooms, not versions of one another: nettles on blue are a gallery window, this is a lamp. The slow lamps would also work on a flat moon jelly window. **My recommendation:** build the flat window first, since the animals are the harder half. Then add the round tank, with the lamps, as its own view.

## D10 What is noticed

- **Ten seconds:** a glowing column of colour.
- **Ten minutes:** the colour has changed and you didn't see it happen.
- **Tenth week:** still a good lamp, not a place with a story. That is what was asked for.
- **Lit room:** fair. The lit wall helps; at its best after dark.
- **Second screen:** the best of the four. Two round tanks 4 m apart is exactly how it would be built. Run the second a few minutes behind in colour, with its own animals.

---

# Side by side

| | As agreed | As recommended | Hardest part | Unknown that matters most |
|---|---|---|---|---|
| `cichlid` | Good | Drop: not supported by the evidence | Fish that hold at 1 m | Whether liveliness suits the room |
| `goldfish` | Good, short fins first | Fin test decides long-finned breeds only | Fins, then wobble | Whether browsing is funny |
| `discus` | Fair; good with a family | Amazon version is better | Holding interest with nothing in the tank | Dark back on this TV |
| `jelly-cylinder` | Good | Flat window is safer and fuller | Clear bells | Whether widening reads as glass |

**Order I'd suggest (the owner decides):** cichlid as the first tank, since it doubles as the test of the shared tank; goldfish once the fin test is done (no token needed); bare discus as a second setting after the Amazon; the cylinder after the flat jelly window.

**What I didn't check:** nothing ran in Unreal. No film was watched, only stills and text. The chase rates come from small single-species groups and were read off printed bar charts. Goldfish and discus motion has no published measurements behind it beyond those cited.

---

# Independent check, 23 Dec 2026

**Confirmed**
- All fish pixel sizes, the chase arithmetic (about 7.5 a minute for 30 fish, a chase in progress about 8% of the time) and the 17/23/58% shares.
- Andries and Nelissen: method, group sizes, pecking order, chasing as the commonest act. Aggression rose with group size in three of the four species, so a mixed 30-fish tank could be livelier than the scaled figure. Keep the dial.
- Tyers spacing (1.24 m same colour, 0.98 m different) and Baran's 14 s against 115 s.
- The discus family: 10 minutes on one parent, the flick across, two weeks of feeding, parents easing off in week three.
- Every Sketchfab id, licence and face count. Pictures looked at.
- The curved-tank widening table, by a separate ray trace: within 0.01. The 73% fill. Both Unreal vertex-move hooks, and Unreal's own warning about its refraction.

**Corrected**
- Our scripted cichlids are recognisable, not convincing. The rock scans are the wrong shapes. Ten free cichlids were overlooked.
- Goldfish don't depend on the Sketchfab token, and the ranchu named was the wrong one to buy.
- Things look reversed through the round tank only from 2.6 m behind it, not 1.4 m.

**Unproven**
- Exact chase rates: the printed charts were too faint to re-read. The axis ranges fit.
- Patch sizes 0.40 and 0.17 m2: the paper exists, but I couldn't find those figures in it.
- Goldfish speeds, foraging abstract, Oldfield, and every behaviour share marked G.
- Any fish moving, any rig, any Fab file opened. Curved acrylic in Unreal.
- That the wide stretch reads as glass and not as a mistake.

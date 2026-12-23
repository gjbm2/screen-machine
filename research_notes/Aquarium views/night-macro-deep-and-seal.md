# Night reef, macro reef, deep sea, and the kelp forest's seal

> **Read this first (checker, 23 Dec).** Written before the owner's latest list (`docs/AQUARIUM_VIEWS.md` section 1). There, the night reef is part of the coral reef, octopus and lionfish included. The macro cast (clownfish in an anemone, shrimps, seahorses, mandarin fish) is part of the living-room reef tank, at life size. The deep sea is a lit view from a deep-sea sphere, murky and not black, with an anglerfish or giant squid from time to time. So "as agreed" below means the earlier wording. **Part C is replaced by `deep-sea.md`.**

**In ten lines**

1. All four are researched **as agreed** in `docs/AQUARIUM_VIEWS.md` section 1. Nothing is dropped; the recommended variant is compared at the end of each part.
2. `macro-reef` is **better placed than the review thought**. Good paid models exist for the clownfish, cleaner shrimp, seahorses and mandarin fish, about £95 in all. The anemone does not exist and must be generated: it decides the view.
3. At 3x magnification 2K to 4K textures are still enough. What magnification exposes is movement: feet, tentacle contact, eyes.
4. `night-reef` is good for moonlight, lionfish and sparks. Corals can't visibly glow by moonlight, but they can under a passing **blue lamp**, and a school of **flashlight fish** would bring real living light.
5. The **octopus is the hardest animal on the whole list**. Good bodies are for sale; no clip can make eight arms hold real rock. About 40 % close up, 60 % half hidden at night (guesses).
6. `deep-sea`: **the doubt here was about a near-black picture nobody is asking for now** (corrected). With powerful lamps and murky blue water it is promising, and an anglerfish, a giant squid and lanternfish are all for sale. See `deep-sea.md`.
7. The seal is **feasible as a passing visitor, not yet as a close one**. A harbour seal swims by a sideways body wave, which our swim shader nearly draws already. About 70 % at 4 m in haze, 35 to 40 % at the glass (guesses).
8. One new piece of plumbing serves all of this: **bone poses computed in Python and sent for a handful of heroes**. Unreal 5.9 has the component for it. Nobody has run it here.
9. Cheapest proof, with nothing to buy: a **free rigged sea slug** put through that bone route.
10. Order I would suggest inside this group: macro's anemone, then the night reef's light and lionfish, the seal as an addition to kelp, the deep sea after the TV test, the octopus last.

**Marks.** **V** = VERIFIED: source, page, abstract, code or picture opened by me or the evidence file. **R** = REPORTED, second hand. **G** = GUESS, including design choices and every percentage of success. "Calc" is my arithmetic. All model verdicts are from sellers' pictures; no model was downloaded.

**Pixels** (calc). The output is 2560 px across 1.66 m, or 1,542 px per metre of screen; the engine may draw half that and upscale. The reef's window shows 1.6 times its own width of world. "3x" below means a world scale of 0.33.

---

# Shared: what these views need that the reef does not

**Bone poses from Python.** The 32-byte record holds a place, a heading, two phases and one bend. It can't express a leg, an arm, a curled tail, a turned head or a fanned flipper.

| Piece | In 5.9? | What we write |
|---|---|---|
| A few heroes | Yes. `UPoseableMeshComponent`, `Source/Runtime/Engine/Classes/Components/PoseableMeshComponent.h`: `BoneSpaceTransforms`, `SetBoneTransformByName` (V) | A **bones message**: root, then one rotation per bone as four 16-bit numbers. The plug-in copies it to the component |
| Many copies | Yes. `InstancedSkinnedMeshComponent.h`, `AnimRuntimeTransformProviderData.h` (V) | Not needed for 1 to 6 heroes |
| Baked clips | Yes. `Plugins/Experimental/AnimToTexture` (V) | A fallback only: clips loop, and feet slide on real rock |
| Bend a mesh along sent points | No ready part for our case | The points message in `jellies.md`, or the record tail in `engine-and-tank-optics.md` C4 |

- **Size:** seal 25 bones, seahorse 20, shrimp 60, octopus 8 arms x 16 points (G). At 60 a second a shrimp is about 30 KB/s (calc). The link does not notice.
- **Cost on the GPU:** a handful of skinned meshes of 30k to 60k triangles should be well under 1 ms (G, not measured). Motion vectors should come from the skinned base class; check a still taken mid-swing.
- `engine-and-tank-optics.md` B3 says seals, octopus and shrimps are "already ruled out". The owner has not ruled them out, so the bones message belongs in that plan as an option. That note otherwise reaches the same component.

**First proof, nothing to buy.** Sea Slug *Chromodoris annae*, Nestaeric, Fab `585518c0-414f-45b3-9752-c941e2b3f24b`: free, GLB 29 MB, 190 joints (not stated in the listing the checker read), several clips, photoreal in its pictures (V). It needs an Epic sign-in. Drive its joints from Python. **Pass:** joints land within 1 px of Python's own sums, no smear, no hitch when it enters.

**One maker covers most heroes.** Nestaeric sells the seal, cleaner shrimp, clownfish, octopus and both seahorses in one consistent, realistic style (V, listings). The seller marks most of them "NoAI", which I read as no use for training AI (G). Buying needs the owner. **Buyers are not all happy** (checker): the seahorse pair averages 1.0 of 5 from two ratings, the same maker's humpback 1.5 from four, no reasons given. Open the free slug before paying for anything.

---

# Part A. `night-reef`

## A1. The picture

A moonlit reef in silver and navy, coral shapes readable, the rippling surface the brightest thing. A lionfish hangs under a ledge with its fins spread. Far off, a loose string of paired blue-white lights winks and turns together. A red octopus with white spots pours itself over a coral head. Where anything moves fast, a few blue sparks follow it. Twice an evening a blue lamp passes and the corals answer in green and orange.

| Reference | Gives | Mark |
|---|---|---|
| iNaturalist 101746268; also 388832513, 141762846, 2821546 | Night octopus: red skin, paired white spots, long arms. The first is best | V, reference only |
| iNaturalist 19131305, 24928668, 380911870 | Lionfish posture and fin membranes | V, reference only |
| `home-reef-and-night.md` B1 | Torch-lit night reef. No natural moonlight photograph was found by either of us | V |

Addresses follow `https://www.inaturalist.org/observations/<id>`.

## A2. Setting and composition

- **Same reef, scale and water; light levels from `home-reef-and-night.md` B2.** As a separate view it should have its **own framing**: lower, with an overhang on one side for the lionfish, a rubble patch for the octopus and open dark water behind for the flashlight fish. Same generator and corals, different seed and window (G).
- **Three light states:** moonlight as the base; **blue lamp**, a timed visit; **no moon**, when the flashlight fish are at their best.
- **Moonlight is 0.05 to 0.1 lux, at most 0.32** (V, Wikipedia). At that level people see no colour. We show the adapted, film-like version.
- **The glow.** The neighbour note's sums (B4) stand: nothing visible under moonlight. Under a strong blue lamp corals do glow, and night divers go to see it. What you would see without a yellow filter is deep blue light with green, orange and red showing through it, not neon on pure black.
- **The lamp:** a diver's blue torch from outside the frame, sweeping for 40 to 90 s and leaving. It needs a real beam in the water, moving shadows, and a source that is never seen (G). A white torch is a useful second kind: it brings back the reds that moonlight hides.

## A3. Cast

| Animal | Size | Count | Speed and habit | Source |
|---|---|---|---|---|
| Night octopus, *Callistoctopus ornatus* | Arms about 6 times the body; span to 2 m | 1 | Hunts at night over reef flats, probes holes, throws its web over small coral heads | V, Wikipedia |
| (Not the day octopus, *O. cyanea*) | Mantle to 16 cm, arms 80 cm or more | | Active by day and at dusk | V, Wikipedia |
| Lionfish | Adults to 47 cm; ours 28 cm | 2 | Hunting, 6.4 ± 3.7 cm/s for the red lionfish, about half its prey's 12.3 cm/s. The devil lionfish is almost never still | V, Peterson 2022 thesis, [eScholarship](https://escholarship.org/uc/item/89n1p8wt) |
| **Flashlight fish, *Anomalops katoptron*** (my addition) | About 10 cm (G) | 20 to 40 (G) | Blinks about 90 a minute at night, open and shut for equal times; feeding, stays open about 89 % of the time. Alone in a tank it swam at 0.19 m/s | V, PMC5298212, PMC7979757 |
| Moray with cleaner shrimps, *Urocaridella* | Moray 0.6 to 1 m (G) | 1 and 2 | Night cleaning, 9 to 12 min a visit | V, PMC11664319 |
| Soldierfish, cardinalfish, sleepers | | | See `home-reef-and-night.md` B3 | |
| Glowing plankton | Points | Only where stirred | *Noctiluca* flash 80 ms, blue | V, Wikipedia |

## A4. Logic

**Existing controllers that serve:** hover, resident, cleaner, the startle rule, the event clocks. The reef clock, shelters, rest and sparks come from the neighbour note.

**New**
1. **Lionfish hunt.** Aim at where the prey *is*, not ahead of it (V, thesis). Advance at 6 to 8 cm/s, pectorals spread. Strike at 5.3 ± 1.8 cm; about three strikes in four succeed (V). If the prey keeps 15 to 20 cm away, carry on slowly, then give up (G for when). Success is quiet: a gulp and the small fish has gone behind the head.
2. **Flashlight school.** Loose schooling plus a blink clock for each fish: 0.33 s open, 0.33 s shut, with jitter. When alarmed they blink faster and close up (V, PMC7979757). Because each fish moves while dark, the lights appear to jump. That is the real effect, and it is free.
3. **Octopus crawl.** In a measured deep-sea species, 3 ± 1 arms were on the ground at once. A patch in mid-arm stays planted; the bend sits at that patch and the stretch just nearer the body; the tip trails (V, *Muusoctopus*, PMC12545212). In the common octopus there is no fixed rhythm between arms, and it crawls in any direction whichever way it faces, by pushing (V, abstract, Levy 2015, [Current Biology](https://www.cell.com/current-biology/fulltext/S0960-9822(15)00266-3)).
   - *Rules:* choose a direction. Pick 2 to 4 arms that point away from it, plant a mid-arm patch, lengthen, release. Other arms probe the rock.
   - *Speed:* 3 to 10 cm/s (G). No published figure found for a reef species.
   - *States:* den with eyes out, creep, web over a coral head (10 to 30 s), jet away, change colour.
4. **Lamp visit** as a headline event.

**An hour:** two or three lionfish approaches, one octopus outing of 3 to 6 min, one lamp, the flashlight school passing several times. **A day:** the view belongs to the evening. By day it could show the reef's own dusk, or keep its private night. **Rare:** the octopus caught in the lamp; a moray swimming; a moonless night that belongs to the flashlight fish; coral spawning, on a few nights after a full moon (V, eLife 2016, PMC4721961), a superb once-a-year event.

## A5. Assets, gaps, routes

| Asset | Source, licence, id | Data | Verdict |
|---|---|---|---|
| Giant Pacific Octopus, Nestaeric | Fab £33.59 `3af8077a-03f2-48d7-9656-b2abd8de8473` | Rigged, animated | Convincing skin and eye. Wrong species: repaint red with white spots, lengthen arms |
| Animated Giant Pacific Octopus, Anees Animates | Fab £23.43 `f4b4ab43-21e0-4ab3-9b97-66daa0b95d68` | Animated | Very good, softer skin |
| Giant Pacific Octopus, BeshMesh | Fab £62.50 `1bd7307a-4571-4020-9773-34ba130a9a61` | Rigged | Good suckers and web, plastic skin |
| *O. vulgaris*, ffishAsia | Sketchfab CC0 `db7cab212b95485d8257deaf951e3706` | 1.24M faces, 4096, static | Real skin, dead pose: texture source |
| Long-armed octopus, ffishAsia | CC0 `acf183a0a0214b58b86b6ad2eeb2eefb` | 706k, static | Best arm proportions, dead pose |
| Realistic Lionfish, Joskata | Fab £15.62 `fb2d4836-3d61-4da8-ab7d-48993c764f3c` | 4096, FBX and Maya, animated, sold as low-poly | **Very good**: striped skin, separate fin rays |
| Luna Lionfish, ffishAsia | CC0 `701f33ba0db84058900232bf7ee91fec` | 546k, 4096, static | Superb shape, mouth open, pale: retint |
| Brutal Moray, ffishAsia | CC0 `f7b2e7e06e454392bf7d7ab739658d57` | 1.99M, 4096, static | Very good |
| Bigfin squid; bobtail squid | CC0 `8457fc5fb9bc4db8a00fdec43a3f4456`; `9fd35c19b930461caca607849edf4a1f` | Static | Extras |

**Gaps:** a night octopus (repaint and re-rig a bought body); a flashlight fish (none on Sketchfab or Fab, V, searched: any small dark fish body plus a bean-shaped light under the eye should do, 85 %, G). Sketchfab downloads need a token.

**Octopus route:** cut the bought animal into mantle, web and eight arms. Give each arm 16 simulated points and bend the arm mesh along them. The web stretches between the first few points of neighbouring arms. **Fallback:** an octopus in its den, eyes and two arms moving, which is also what one mostly sees (75 %, G).

## A6. Engine

| Need | In 5.9? | We write | Cost, fallback |
|---|---|---|---|
| Moving lamp with beam | Yes, spot lights in volumetric fog; many-light path in `Renderer/Private/MegaLights/` (V) | One light following a scripted hand path; white-to-blue coral colours, already needed by `home-reef` | Not measured. Fallback: no visible beam, only the lit patch |
| Lights on fish | The brightness is per animal | Put a light level in the record's spare 16 bits | Bright spot and small halo in the shader, no real light cast |
| Faint small lights under the upscaler | `r.TSR.ShadingRejection.ExposureOffset`, `TemporalSuperResolution.cpp:226` (V) | Tune at night exposure | Keep points at 2 px or more |
| Octopus arms | See Shared | Arm simulation in Python, arm mesh along points | Largest single job in this note |
| Lionfish fins | Not in the present swim | Slow bend along each ray, lagging the body | Small |

**The record can't carry:** arms, raised spines, colour change, lamp aim. The spare 16 bits cover one of light or colour, not both.

## A7. What gives it away

| Tell | Cure | Check |
|---|---|---|
| A blue filter over noon | Levels and shadows from the neighbour note | Side by side with day |
| Corals shining by themselves | Remove the constant glow, `coral.hlsl:32` today (V) | Lamp off: coral darker than sand |
| Twinkling fairy dust | Sparks only where something moves | Still water shows none for a minute |
| Flashlight fish as fairy lights | Shared heading, own blink, light under the eye, dark body crossing in front | Real clip beside ours |
| Octopus arms sliding or crossing rock | Planted patches; push every point out of the rock | Draw planted patches: drift under 2 mm |
| Arms waving like snakes | Bend travels from base to tip and only free arms move | Count arms down: 2 to 6 |
| Lionfish as a stiff toy | Constant small correction, fin lag | Watch one for a minute |

## A8. First spike and the result that kills it

1. **Light and points on the TV.** The neighbour note's five stills, plus a 60 s clip with 30 blinking 2 to 4 px lights, sparks and one lamp sweep, through the real video path. **Kills the view's own case:** the lights smear or vanish in the video, or the moonlit reef only reads in a black room.
2. **Octopus on paper.** Eight arms over our real rock in Python, drawn as plain tubes, beside a real clip at the same size. **Kills the crawling octopus, not the view:** after three rounds it still reads as a machine or a spider. Then use the den.

## A9. Verdict

| As agreed: a view of its own | As recommended: the reef's own night |
|---|---|
| **Good, could be superb.** Its own framing and cast (octopus, flashlight fish, moray, lamp) make it more than a recolour. Moon 75 %, lionfish 75 %, flashlight fish 80 %, octopus 40 to 60 % (G) | **Good and nearly free** once dusk exists. Loses the framing made for night, and probably the octopus and lamp |
| Costs the octopus and a second layout, for a view used mostly in the evening | Gains a real evening: people see night arrive |

They do not exclude each other: the reef can have a night, and `night-reef` can follow with its own corner if the first is loved. "Glowing by moonlight" is the only part of the agreed text that can't be honest as written; the lamp supplies the glow.

## A10. What is noticed

**Ten seconds:** moonlight, then a lionfish. **Ten minutes:** the winking school, a stalk, a spark behind a tail. **Tenth week:** the octopus's favourite holes; the lamp; spawning night. **Lit room:** weak; hold it at the brighter "quiet period" level or offer it only when the lights are down. **Second screen:** the same reef round the corner. The flashlight school crosses from one to the other; the octopus lives in one.

---

# Part B. `macro-reef`

## B1. The picture

One magnificent anemone fills the middle and right of the frame, 80 cm across on the wall, tentacle tips glowing with daylight against soft dark-blue water. A clownfish as long as a hand looks out. A red-and-white cleaner shrimp stands on the rock, feelers sweeping. To the left a tiger-tail seahorse holds a sea fan with its tail. In the rubble below, at dusk, a mandarin fish.

| Reference | Gives | Mark |
|---|---|---|
| iNaturalist 61179899, 206649153, 174377492, 79567483 | *Heteractis magnifica*: purple; and green with an orange column | V, reference only |
| iNaturalist 377068403, 1961720, 37793064 (CC BY) | Cleaner shrimp, two of them at a moray | V |
| iNaturalist 151461267, 338570211, 61751944 | Seahorses holding on | V, reference only |
| iNaturalist 137212844 (a pair), 309836063, 20751199 | Mandarin fish | V, reference only |
| The moving clips in `home-reef-and-night.md` A1 | Clownfish pushing through tentacles, 1080p | V there |

## B2. Setting and composition

- **Magnification 3x.** The window shows 0.55 x 0.31 m of reef (calc). Allow 2x for the anemone alone and 4x as the limit; tune once by eye.
- **What the sizes become** (calc, at the glass):

| Animal | Real | On the wall | Output pixels |
|---|---|---|---|
| Anemone, 27 cm | 0.27 m | 81 cm | 1,250 |
| Tiger-tail seahorse | 15 cm | 45 cm | 700 |
| Clownfish | 8 cm | 24 cm | 370 (reef angelfish today: 270) |
| Mandarin fish | 6 cm | 18 cm | 280 |
| Cleaner shrimp body | 5.5 cm | 16 cm | 255 |
| Shrimp feeler, 0.3 mm thick (G) | | 1 mm | 1.4 |
| Pygmy seahorse | 2 cm | 6 cm | 93 |
| Sexy shrimp, *Thor*, 1.3 cm (G) | | 4 cm | 60 |

- **Magnification also multiplies speed.** A 10 cm/s dart crosses at 30 cm/s. Keep the surge to 1 to 2 cm of reef, or the picture heaves (G).
- **Light:** shallow, bright and soft, 8 to 12 m; caustics large and gentle; far water slightly out of focus, as a macro lens would show it. Keep the whole cast sharp (G).
- **An honest frame.** Seahorses and host anemones are not neighbours: tentacles sting and seahorses barely swim. This is husbandry knowledge from memory (G). So: anemone centre-right; sea fan at the left, a clear 15 cm of reef away; rubble pocket below for the mandarins. All of the agreed cast then share one window without a false scene.

## B3. Cast

| Animal | Size | Count | Movement and habit | Source |
|---|---|---|---|---|
| Magnificent anemone | Disc 20 to 50 cm, to 1 m; tentacles over 8 cm, finger-tipped, paler tips | 1 | Sways, shrinks from touch, folds up partly showing its column | V, Wikipedia; folding G |
| Clownfish | 8 to 9 cm; female largest, strict order of size | 2 adults, 1 or 2 small | Bathes in tentacles, short sallies, returns; at night stays in and fans the anemone | Size R; fanning V, PMC5529556 (a related species) |
| Cleaner shrimp, *Lysmata amboinensis* | 5 to 6 cm; white feelers | 2 | Rocks from side to side; feeler whipping goes with cleaning | V, Wikipedia; Caves 2018, 2019 abstracts |
| Sexy shrimp, *Thor* | About 1.3 cm (G) | 3 to 5 | Lives on anemones, tail curled over its head, bobbing | V, Wikipedia |
| Tiger-tail seahorse, *Hippocampus comes* | To 18.7 cm | A pair | Holds on by the tail; pairs; mostly active at night | V, Wikipedia |
| Pygmy seahorse, *H. bargibanti* | Under 2 cm | 1, option | Lives only on *Muricella* sea fans, 10 to 40 m | V, Wikipedia |
| Mandarin fish | About 6 cm | 1 male, 2 females | Hops over rubble; about sunset a pair rises side by side up to 1 m | R, Sadovy 2022, Environ Biol Fish 105:699 |

**Seahorse fin:** the back fin beats at 30 to 42 Hz (R). Sixty frames a second can't show that; drawn as a wave it would crawl or run backwards. Draw a soft blurred fan with a faint shimmer.

## B4. Logic

**Existing:** the anemone controller already keeps clownfish in a dome over an anemone, and the cleaner controller already takes clients (V, `brain.py`). Hover serves mandarins and seahorses with new limits.

**New**
1. **Tentacles.** 200 to 600, each a short chain of 5 or 6 points: rest shape, shared surge, slow private wander, and a push from the clownfish's body, recovering in 1 to 2 s (G). `home-reef-and-night.md` A4 holds the measured tank movement and shares this generator; on the open reef the shared surge is stronger.
2. **Clownfish contact.** The fish wriggles in; tentacles part ahead and close behind. Both sides must move.
3. **Legs.** Each walking leg has a planted foot. When its foot is too far behind, it lifts, swings and lands, next leg after its neighbour. Two-joint geometry finds the knee; feet are placed by sampling the rock, as fish avoidance already does. Leg timing is G: no measured gait was found for this shrimp.
4. **Feelers** as slow whipping strands; small swimming legs under the tail as a phase wave.
5. **Seahorse:** tail curl around a chosen branch, slow bow and turn, eyes that move separately, a rare drift to another branch, a very fast snap at food. A pair greets at dawn (G).
6. **Mandarin dusk:** ties to the reef clock. Hide by day, hop out near sunset, one or two rises, a quick puff of eggs, gone.

**An hour:** clownfish always; the shrimp wanders and settles twice; the seahorse shifts once; the anemone changes shape slowly. **A day:** mandarins at dusk; at night the anemone draws in, the clownfish sleeps in it, the seahorses stir. **Rare:** a passing fish stops to be cleaned, huge in the frame; the shrimp moults and leaves its shell; the clownfish lay eggs beside the anemone and fan them for about a week (G). The last is the best tenth-week event in this note.

## B5. Assets, gaps, routes

| Asset | Source, licence, id | Data | Verdict |
|---|---|---|---|
| Orange Clownfish, Nestaeric | Fab £28.12 `e0bfc032-f9ce-4a26-af75-56993b10bc87` | GLB, rigged | **Very good.** Clean fins, deep colour |
| Clownfish, OctoMan | Fab $14.99 `47d61647-b710-4c79-848a-353211fec73d` | Rigged | Good second |
| Clownfish, ernielo18 | Sketchfab BY-NC `fd393e0b695842629bc8e861d6499c09` | 5k faces | Distance only |
| **Pacific Cleaner Shrimp, Nestaeric** | Fab £33.59 `367000e5-d0a1-4ac8-a117-3234b0e1e2da` | FBX, GLB 34 MB, rigged | **Excellent.** Clear shell, fine legs, long feelers |
| **Tiger Tail Seahorse, pair, Nestaeric** | Fab £28.12 `af35f093-13b9-49c8-b3b9-fbe8116999a1` | 20 clips, incl. idle, swim forward, swim backward | **Excellent**, holds up in the seller's close-up. Two buyers, 1.0 of 5 |
| Bargibant's Seahorse, Nestaeric | Fab £28.12 `8f92beec-3b99-4e95-930e-3637a5900445` | Comes with its sea fan | **Excellent**; the fan is useful too |
| Seahorse Animated, Joskata | Fab £7.80 `194f8b38-b02d-4281-9a7b-ba82bf51d230` | Rigged | Good, spiny; a cheap second |
| Seahorse scan, rigsters | Sketchfab CC BY `2651aa6a55944f34abdd12f29dcf99a2` | 48k, 8192, static | Dried specimen: shape only |
| **Mandarin fish, M. Nesterov** | Fab £4.68 `51597ef5-0178-48c3-8aa6-255d33ca114e` | GLB, FBX, 7 clips | **Very good** pattern, slightly drawn-looking |
| Golden anemone, Xavi | Fab £5.46 `dfcc11da-3314-4e4f-9bd4-82384dde063c` | Low poly | Wrong species, bare; no |
| Pink anemone, 4DMax | Fab $5.99 `cafc947e-ebce-4e9b-9a24-f5b79b9b28f9` | Looks AI-made | Wrong kind; no |

Without the pygmy the set is £94.51; with it £122.63 (calc). There is no free route to this cast at this size.

**Gaps**
- **Anemone:** none usable, free or paid. Generate it: disc, folded column, crowded tapered tentacles with rounded pale tips, light passing through the flesh. **65 to 70 %** (G).
- **Sexy shrimp:** no model on Fab or Sketchfab (V, searched). Reshape and repaint the cleaner shrimp: short body, tail over head, white blue-edged patches. At 60 px, 60 % (G).
- **Whether the shrimp's clips include walking** is not stated in what I could read.

## B6. Engine

| Need | In 5.9? | We write | Cost, fallback |
|---|---|---|---|
| Scale per view | No: one global 1.6 today | Per-view scale; every fixed length in water, waves and avoidance checked at 0.33 | Shared with all tanks |
| Tentacle flesh | Yes: subsurface shading models | Tentacle material; chains sent as points | 600 x 6 points x 6 bytes is about 22 KB a frame, 1.3 MB/s (calc). Fallback: chains only near the fish, shader sway elsewhere |
| Legs, tails | See Shared | Bones message, leg solver | Fallback: shrimp standing still with live feelers, which it does much of the time |
| Thin feelers | Thin parts vanish under the upscaler | Minimum width about 1.5 drawn pixels, faded to match | See `jellies.md` on ghosting |
| Soft background | Yes: depth of field | Settings | Fallback: haze |

The frame should be **cheap**: half a square metre of reef and ten animals (G). **The record can't carry** legs, tail curl, eye direction, tentacles or a mouth.

## B7. What gives it away

| Tell | Cure | Check |
|---|---|---|
| Rubber anemone | Light through tips, colour from base to tip, no two tentacles alike | Still beside a photo at the same size |
| Tentacles in step | Private wander plus shared surge | Neighbours agree, far sides don't |
| Fish passing through tentacles | Push, then slow return | Slow motion, no crossings over 2 mm |
| Sliding feet | Planted feet | Foot drift under 0.5 mm, 2 px |
| Glass eyes | Wet highlight, ring of colour, small movements | Eye crop at 1:1 |
| Shimmering seahorse fin | Blurred fan | Look for crawl at 1 m |
| "Everyone at once" | Shrimp, seahorse and mandarin have own hours | Average on stage under three kinds |
| Toy scale, everything giant | Slow light, fine sand and small life for scale | Ask a viewer how big it is |

## B8. First spike and the result that kills it

**One generated anemone and one clownfish at 3x, moving, in plain white light, 30 s, beside the real clip scaled to match.** It is nearly the same test as `home-reef` A8, only larger: run once, judge at both sizes. The clownfish may be a stand-in.

- **Pass:** from 2.7 m the owner has to look twice; from 1 m the tentacles still read as flesh.
- **Kills the view:** after three rounds it still reads as rubber, noodles or hair. No other cast member can carry the frame, except a smaller scene around the sea fan and seahorses, worth putting to the owner then.
- **Second spike:** the free sea slug through the bone route, then the shrimp walking on real rock. Failure costs the walk, not the view.

## B9. Verdict

| As agreed: its own view, full cast | As recommended: anemone and clownfish in the living-room tank |
|---|---|
| **Promising: could be superb.** Unlike anything else on the list, strongest colour, a cheap frame, cast mostly for sale. Whole view 55 to 60 % (G), nearly all of the risk in the anemone | **Lower risk.** The same clownfish is 123 px rather than 370, so flaws are smaller, and so is the wonder |
| Costs about £95 to £123 and the bones message | The owner's merged list keeps the seahorses and mandarin fish, at life size (corrected); the shrimp shrinks to 85 to 100 px |

The review's reason was "magnifies everything, from the weakest models". The evidence contradicts the second half: these are among the best models found. The first half is true of the anemone. The same spike decides both versions, so nothing need be decided before it.

## B10. What is noticed

**Ten seconds:** the clownfish, at a size nobody expects. **Ten minutes:** the shrimp's feet and feelers; a seahorse you had not seen. **Tenth week:** the eggs, the order among the clownfish, mandarins at dusk. **Lit room:** strong, among the best on the list: bright, coloured, high contrast. **Second screen:** a different close-up a few metres along the same reef, such as the sea fan with its seahorses. That gives each part of the cast more room.

---

# Part C. `deep-sea`

> **Out of date: use `deep-sea.md`.** This part assumes near-black water at 300 to 400 m. The agreed view has powerful lamps and murky water. Still useful here: *Apolemia*, the touch-then-light rule, the lanternfish's habits and the daily rise and fall.

Comb jellies, the near-black TV test and its pass marks are in `jellies.md` Part B; not repeated here.

## C1. The picture

Blue-black water, a little paler at the top. A siphonophore metres long hangs in a loose curve across the whole frame, a glass rope hung with hair-fine threads. A comb jelly slides past with rainbow lines running down it. Small silver fish hang head-up at different depths. One brushes the rope, and a blue light runs along it and dies.

| Reference | Gives | Mark |
|---|---|---|
| iNaturalist 402476157, 144983626 | *Apolemia*: superb, the target | V, reference only |
| iNaturalist 35020385, 213734131 | *Nanomia* | V, reference only |
| NOAA Ocean Exploration: [siphonophore 2015](https://oceanexplorer.noaa.gov/okeanos/explorations/ex1504/dailyupdates/media/video/sipho-0809/sipho-0809.html), [comb jelly 2021](https://oceanexplorer.noaa.gov/okeanos/explorations/ex2103/gallery/media/ctenophore-video.html), [highlights](https://oceanexplorer.noaa.gov/multimedia/video-playlist-ex1708-wow/) | Real movement under a submersible's lamps | V, pages found; terms of use not confirmed |

## C2. Setting and composition

- **300 to 400 m, not the true deep.** A trace of blue daylight still comes from above, so the screen is a gradient of about video codes 10 to 25 rather than black. That is honest, and it is the TV's best chance (depth and codes G).
- **Two lights.** The faint blue from above, with the animals as pale shapes; and a **submersible's lamp** from one side, drifting through for minutes at a time, which shows the glass, silver and rainbow. The rainbow on comb jellies is reflected light and *needs* the lamp. Only the blue flashes are their own light.
- **Scale 1.0**, window 1.66 x 0.93 m. Marine snow falls slowly.

## C3. Cast

| Animal | Size | Count | Movement | Source |
|---|---|---|---|---|
| **Siphonophore, *Apolemia*** (hero) | Metres long | 1 | Drifts, coils, slowly tows itself | Length R; shape V, photos |
| Small siphonophore, *Nanomia bijuga* | Swimming part 13.9 ± 4 mm in the lab | 3 to 6, enlarged | 65 mm/s cruising, 157 mm/s escaping with all bells together (a large colony of 20 bells; the lab average had 9, so expect slower); turns at 104°/s on average | V, PMC6784285, PMC9894174 |
| Comb jellies | About 10 cm (G) | 2 or 3 | See `jellies.md` | |
| Lanternfish | 5 to 8 cm (G) | 15 to 40 | Often hang head-up or head-down; about 2 cm/s by day; 10 to 30 cm/s while migrating | R |
| *Atolla* jelly | About 10 cm (G) | Rare | Rings of blue light run round it at 5 to 50 cm/s when attacked | R |

At life size *Nanomia*'s swimming part is only 21 px (calc). Either enlarge it two or three times or make *Apolemia* the hero. I recommend the second.

**Colour of the light:** siphonophores near 450 and 486 nm (R), comb jellies 458 to 501 nm (V). Blue to blue-green, never violet or neon.

## C4. Logic

**Existing:** hover and startle for the fish; the event clocks. **New:**
1. **Colony.** The follow-the-leader chain from `jellies.md`, 60 to 100 points. Swimming bells fire at about 3 Hz, out of step when cruising and together when escaping (V, *Nanomia*; applying it to *Apolemia* is G). Threads hang out while fishing and pull in when it moves.
2. **Touch, then light.** A flash starts only where something touched, runs along the body and fades within 1 to 2 s (G). Siphonophores light only when disturbed (R); unprompted flashes are rare, about 5 an hour at 4,700 m (R). So constant pulsing would be false. The honest way to get more light is more encounters.
3. **Lanternfish.** Hang, tip, turn; brief tail flashes under 0.4 s (R); drawn to the lamp, then scattering.
4. **Daily migration.** Lanternfish and siphonophores rise at dusk and sink at dawn. This is the view's one real clock.

**An hour:** two lamp passes, three to six flashes, the colony in and out of frame. **A day:** the migration; blue at noon, near-black at night. **Rare:** an *Atolla* alarm; the whole colony lighting end to end; a large dark shape crossing the lamp.

## C5. Assets, gaps, routes

| Asset | Source, licence, id | Data | Verdict |
|---|---|---|---|
| *Nanomia bijuga*, live laser scan | Sketchfab **CC BY** `bf0b8d2378914a66a2e1f94f63d63543` | 124k faces, texture 256; listed with 2 animations, contents not seen | Excellent shape, no colour |
| *Apolemia*, live scans | BY-NC-SA `7c25c69d83604e12b34c96f515aecaf2`, `2b6dca3f92a6462c822bcf70f486092d` | 105k, 139k; each listed with 2 animations, contents not seen (corrected from static) | Best source for its units |
| *Praya*; *Marrus*, live scans | BY-NC-SA `1b68540b71fc435c92614963a022a00c`; `18d3bf13e5474c36aa1e655ce03c1c60` | 1.56M; 950k | Shape sources |
| *Marrus* | CC BY `4a9d9b8553b14ccda32033cbb6c2c9b7` | 35.6k, 2048, animated | Clean, glassy, diagrammatic; usable small |
| *Praya dubia* | Fab £39.84 `523324bf-9bd4-4a9c-9532-07a7a355a61a` | FBX, static or rigged not checked | AI-made and wrong: beaded neon string. No |
| *Neoscopelus microchir* | CC0 `3060eb2ab3724241aa0974c4f0860f2a` | 419k, 4096, static | Close relative of lanternfish, good condition, pink-red |
| Deep-sea smelt | CC0 `be324f9f5d194851bd951622399f1389` | 288k, 8192, static | Second body |
| Comb jellies | See `jellies.md` Part B | | |

**Gaps**
- **Lanternfish: for sale after all** (corrected). Fab `020035c9-504d-415f-a539-b66206d1cb0f`, genz3d, £7.02, and `57786209-3320-4213-8738-3c95b16f3be7`, Ali 3D, £3.89. Right shape, scales and belly lights; the eye is too big and white. Good at 60 to 120 px. Recolouring the *Neoscopelus* scan is the fallback.
- The pack `f4dd8148-cf69-42db-bb8b-9b9947221463` (£18.74) has an anglerfish, viperfish, giant squid, siphonophore and others, rigged and animated, but 2,000 to 6,300 triangles each. They look like game props: far distance only.
- **Siphonophore:** units taken from the scans, repeated and varied along a chain, with thousands of fine threads. 65 % on form (G).

## C6. Engine

| Need | In 5.9? | We write | Cost, fallback |
|---|---|---|---|
| Clear bodies in layers | Yes, sorted; see `jellies.md` 6 | As there | Fallback: a masked glassy look for small animals |
| Long colony | No ready part | The points message, 100 points and unit phases | Shared with jellies |
| Light running along a body | No | A flash start time and place, so the shader runs the wave; needs one new event or the record's spare bits | Small |
| Lamp in water | Yes: spot light in fog | Shared with `night-reef` | Fog noise at near-black is a risk |
| **Near-black picture** | Not an engine matter | 10-bit video would help most | The TV's dimming stays whatever we do |

**The record can't carry:** a colony's shape, its unit phases, a flash's origin.

## C7. What gives it away

| Tell | Cure | Check |
|---|---|---|
| Grey glow, bands, halo that follows an animal | Blue-black floor, dither, 10-bit | `jellies.md` patches A to F |
| Neon jungle | Light only on touch | Count: under 10 flashes an hour |
| Rainbow without a lamp | Tie it to the lamp | Lamp off: no rainbow |
| Beads on a string | Vary unit size, angle and age along the chain | Two spans must differ |
| Threads crawling | Minimum width, fade | 60 s clip at drawn resolution |
| Fish parked upright like bottles | Drift, small tail beats, turns | Watch one for a minute |

## C8. First spike and the result that kills it

1. **The near-black test** on both real TVs, no Unreal, as set out in `jellies.md` B8. Add one patch: a 2 px bright thread curving across the frame, moving at 2 cm/s. **No longer kills the view** (corrected): with a lit, murky ground, a halo or pumping means raising the lamps or the haze. It matters for the short lamps-down spells.
2. **Then the *Apolemia* chain**, 60 s, beside the NOAA clip. **Kills the hero:** still reads as a bead necklace after three rounds.

## C9. Verdict

| As agreed: near-black, own light, three kinds of animal | As recommended: wait for the test |
|---|---|
| **Corrected: promising under the owner's lit brief.** The 25 to 30 % and 50 % first given here were for a near-black picture and don't apply. The squid's arms are now the hard part (`deep-sea.md`) | **Not a reason to wait.** The TV test takes no modelling and still informs the reef at night |
| "Making their own light" is honest as events, not as a steady glow. Between flashes the lamp must carry the picture | In the meantime comb jellies could visit the lit-blue jellyfish tank |

## C10. What is noticed

**Ten seconds:** a long glass rope in the dark. **Ten minutes:** a flash, if lucky. This is the thin part. **Tenth week:** the evening migration; the end-to-end flash. **Lit room:** a near-black picture would probably fail (G); the lit one should do better. **Second screen:** one colony running out of the first screen and into the second, with 4 m of wall between: the best two-screen idea in this group.

---

# Part D. The seal in `kelp`

The forest itself is in `kelp-and-school.md`.

## D1. The picture

Green-gold light through the fronds. A spotted seal slides out from behind a stipe 4 m away, upside down, rolls upright without effort, looks at you for a second and is gone behind the next. Eight seconds.

Reference: a harbour seal in a kelp forest, [Smithsonian Ocean](https://ocean.si.edu/node/109173) (V, reference only). I found no openly licensed clip of a harbour seal in kelp. That is a real gap, since the test needs one; a stock clip could be watched, not kept.

## D2. Setting and composition

- A harbour seal is up to 1.85 m and 55 to 168 kg (V, Wikipedia). Ours: 1.6 m.
- At the reef's scale of 1.6 and 4 m behind the glass it is about **800 px, or 52 cm on the wall** (calc). The window is about 5 m wide there, so at 1.2 m/s it crosses in about 4 s (calc). At the framing proposed in `kelp-and-school.md` (scale 1.0, eye 1.5 m from the glass) it is about 670 px and crosses 6 m in about 5 s (calc). Distance hides skin and eyes, not movement.
- Backlight and fronds in front help more than anything else. Enter and leave behind fronds, never at the frame's bare edge.

## D3. Cast

| Seal type | How it swims | For us |
|---|---|---|
| **Harbour seal** (fits every cold kelp coast) | Sideways body wave, hind flippers sweeping in turn, front flippers held in | **The easier one** |
| California sea lion (true for California kelp) | Flies with its front flippers, about 1 s a stroke (V, PMC12730486); 0.8 to 1.2 strokes/s with glides (R, Tift); turns within 0.16 body lengths (R, Drago 2025) | Best scan, harder movement |

One animal. A second only as a rare event.

**Measured movement, true seals**

| Quantity | Value | Mark |
|---|---|---|
| Speeds tested | 0.6 to 1.42 m/s, harp and ringed seals | V, Fish 1988, J Exp Biol 137:157, abstract |
| Pattern | Alternate sideways sweeps of the hind flippers with sideways bending of the body. Beat rate rises in line with speed, amplitude constant | V, same |
| Beat rate, harbour seal | 60 to 78 a minute at 1.0 to 1.4 m/s | R |
| Side-to-side size along the body | 2 % of length at the nose, 1 % at 40 %, 13 % at the tail, each side | V, Fardi 2025 |
| Body wavelength | 1.0 to 1.2 body lengths | V, same |
| Strouhal number | 0.2 to 0.35 | V, same |

**Cross-check** (calc): at 1.2 m/s, 1.6 m long and Strouhal 0.3, the beat is 0.87 a second against the reported 1.0 to 1.3. Close enough to trust the shape; use the reported rate and slightly less sweep.

## D4. Logic

**Existing:** the visitor controller and event clock. The swim shader already draws a sideways wave that grows towards the tail; put these numbers in.

**New**
1. **Stroke and glide:** 3 to 6 beats, then a glide of 2 to 5 s with the body straight (G).
2. **Roll.** Seals glide on their side and back (G). Our animals only bank a little in turns (V, `animals.py:139`), so roll must become part of the path. The record's rotation can already carry it.
3. **Look.** Head and neck turn before the body does; a pause to stare at the glass.
4. **Path** through gaps between stipes, with fronds pushed aside in its wake.
5. **Breath.** It arrives from above and leaves upward, trailing a few bubbles. Never let it stay ten minutes without going up.
6. **The others react:** fish close up and move off.

**An hour:** none or one visit, 6 to 20 s. **A day:** two to five, more at dawn and dusk (G). **Rare:** a slow visit to the glass, only if that passes its own test; two chasing; one asleep, hanging upright.

## D5. Assets, gaps, routes

| Asset | Source, licence, id | Data | Verdict |
|---|---|---|---|
| **Spotted Seal, Nestaeric** | Fab £33.59 `a66447f6-128c-4c2a-a64b-d2a08e168147` | FBX, rigged, 18 clips: 14 on land, 4 in water | **Best.** Realistic wet spotted coat, whiskers, hind flippers. A largha seal, all but identical to a harbour seal |
| Seal, RifatBilalov | Fab £23.43 `e2af1e86-4f39-43e8-8025-cc3e0967eb3e` | 9,900 tris, 2048, 55 clips including swimming | Decent shape, plain dark skin. Far use |
| Common Seal, Nyi Nyi Tun | Fab £20.30 `8f007594-1410-4200-b3f8-016d6f0f8190` | 34,710 tris, 4K, 1 clip | Toy-like face |
| Harbor Seal, CastelBravo | Fab £0.77 `6b7e21ad-3a37-4f86-b492-74fdc4897480` | AI-made, static | Good stills; no rig |
| **California Sea Lion, Digital Life 86** | Sketchfab BY-NC `3a0cef26f2ec4e17907bb43e53b5b471` | 149,956 faces, 8192, static | **Best shape of all**, with plain smooth skin: made from photographs of a live 1.80 m swimming female. Needs a token and our own rig |
| Digital Life 85 | Same `03b669280cc6464c8ea8ab7b48128259` | 1.85M, 4096, static | As above, 1.88 m |

**Gap:** no free scan of a true seal's body; only skulls, cartoons and an AI-made one. **Route:** buy the Spotted Seal, drive its bones from the measured wave, use its clips only as a guide to how the skin should bend. If we don't buy, rig the sea lion scan with front-flipper strokes; lower odds at every distance (G).

## D6. Engine

| Need | In 5.9? | We write | Cost, fallback |
|---|---|---|---|
| Body, neck, flippers | See Shared | About 25 bones from Python | Fallback: the present swim shader with seal numbers, for 5 m and beyond |
| Hind flippers opening and closing | Bones | The trailing one closes on the return stroke (G) | Leave out beyond 5 m |
| Fronds pushed aside | Depends on how kelp is drawn | A moving push, like the diver's wake | Leave out |
| Fur and whiskers | Hair strands plug-in exists (V) | Not wanted: wet fur lies flat. Shine and a normal map; whiskers as thin cards | |

**The record can't carry** neck, flippers or belly movement. It can carry a distant seal, roll included.

## D7. What gives it away

| Tell | Cure | Check |
|---|---|---|
| Swims like a fish or a dolphin | Sideways, stiff front 40 %, long glides | Overlay the measured curve |
| Up-and-down tail beat | Never | Same |
| Turns like a car | Roll into turns, head first | 20 turns drawn from above |
| Stiff sausage body | Neck and belly bones, skin sliding | Mid-turn still |
| Glides with the clip's rhythm | Phase from speed | Two passes must differ |
| Dead eyes | Large, dark, wet highlight | Only matters inside 3 m |
| Too frequent | Two to five a day | Log |

## D8. First spike and the result that kills it

**On paper first, before buying.** The seal's centre line and outline in Python, driven by the measured wave with roll and glide, drawn as a silhouette at 700 to 800 px beside a real clip.

- **Pass:** shown five of each in mixed order as silhouettes, a viewer can't reliably pick ours.
- Then buy, and repeat the test in the kelp at 4 m.
- **Kills the near visit:** the 2 m version fails after three rounds. **Kills the seal altogether:** the 4 m version fails too. The kelp forest does not depend on it.

## D9. Verdict

| As agreed: "a seal now and then" | As recommended: kelp without the seal |
|---|---|
| **Feasible.** The wording already asks for the easy case: rare and passing. 70 to 75 % at 4 m or more; 35 to 40 % at the glass (G) | **Safe for the first version of kelp**, and leaves room for the seal later |
| Costs £33.59, the bones message and a careful week-one test on paper | Loses the thing people would talk about |

The review's reason, "a swimming mammal is very hard", holds for dolphins, sea lions and close views. It is overstated for a harbour seal at a distance, whose movement is published and close to what we draw. The two positions meet if kelp is built first and the seal is added when it passes.

## D10. What is noticed

**Ten seconds:** nothing; it is not there, and kelp must stand alone. **Ten minutes:** a shape between the stipes: "was that a seal?" **Tenth week:** people still look up for it. Rarity is the whole value. **Lit room:** good, a dark shape on bright water. **Second screen:** out of one, and four or five seconds later into the other. It would make two screens one place better than anything else here.

---

# What to do, in order

1. **Anemone and clownfish**, judged at life size. Decides `home-reef`, which now holds the macro cast.
2. **One TV session:** the near-black patches, the night stills, and the clip of blinking lights. Decides how far the reef's night can go; for `deep-sea` it only tunes the lamps-down spells.
3. **Free sea slug through the bone route.** Decides shrimp, seahorse, seal.
4. **Seal and octopus on paper**, in Python only, before any purchase.
5. **Purchases, only after their test:** seal £33.59; octopus £33.59; macro set £94.51 to £122.63; lionfish £15.62, or the free scan. All of it: £205.43 at listed prices (calc).

**Weakest points of this note.** Every percentage is a guess. Models were judged from sellers' pictures, never opened, so joint count, pose and clip quality are unknown. Harbour seal beat rates are second hand. The octopus gait comes from a deep-sea species. The bone route is read from source, not run. That seahorses and anemones don't mix is from memory. Several numbers come from abstracts or Wikipedia, because the full papers refused access.

---

# Independent check, 23 Dec 2026

**Confirmed**
- Every Fab and Sketchfab item named exists at the price, licence and size given, apart from the corrections. Pictures looked at: the shrimp, seahorses, clownfish, lionfish, seal and octopus are very good to excellent. Totals of £94.51, £122.63 and £205.43 add up.
- Pixel sizes, crossing times, message sizes and the 0.87 beats a second.
- In the 5.9 source: the poseable component and its two entry points, the many-light path, hair strands, the baked-animation plug-in, the exposure setting for faint lights. In our code: the constant coral glow and the small banking.
- Lionfish (6.4 against 12.3 cm/s, three strikes in four succeed), flashlight fish, moray cleaning, octopus arms (3 on the ground, 2 to 6), *Nanomia*, sea lion stroke. From abstracts: seal speeds and sideways sweep, the 2025 seal model's ranges, the octopus crawling with no fixed rhythm.
- No anemone worth using. No flashlight fish or sexy shrimp on Fab.

**Corrected**
- Deep sea was judged on the wrong picture. It should not have been called doubtful for the picture now agreed.
- Lanternfish models exist. Two siphonophore scans may move.
- Poor buyer ratings on one maker's seahorses and whale.

**Unproven**
- Every percentage.
- The bone route: read in source, never run. The generated anemone. The octopus's arms.
- What any paid model is like inside: joints, rest pose, clips.
- Harbour seal beat rate (60 to 78 a minute). The 5.3 cm strike distance: the published abstract says only under 9 cm. The 2, 1 and 13% body-wave sizes.
- How the TVs treat small blinking lights.

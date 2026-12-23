# Deep sea (`deep-sea`)

Researched 23 Dec 2026 to the owner's brief: a bathosphere's thick window, powerful lamps, murky and intriguing water, anglerfish and giant squid from time to time. For this view it replaces Part C of `night-macro-deep-and-seal.md` and the deep-sea parts of `jellies.md`. Everything here is a recommendation.

**V** = I opened the source or looked at the picture, or worked it out here. **R** = reported by the page or search result linked. **G** = my guess, to be tuned by eye.

## Ten lines

1. **Real deep-sea film is mostly navy or slate blue, not black.** Water in the best clips measures about RGB (31,65,85) and (38,82,157). That is also the range our video handles well.
2. **The missing ingredient is a lamp off to one side.** Two lamps on the sphere alone left the water nearly black in my sums. A third lamp on a mast, out of sight, makes a blue glow that animals cross as dark shapes, then turn to colour as our own lamps catch them.
3. **What grips in real footage is the approach:** a faint pale streak at the edge for several seconds, then arms bursting open. Never fade an animal in; let it come through the edge of the light.
4. **Regular life always:** marine snow, comb jellies, lanternfish, part of a very long siphonophore. **Visitors every 4 to 7 minutes. One big event about every 10 to 15.**
5. **Giant squid:** a glimpse most hours and one full visit in the first two hours of an evening. Bronze and silver, not red.
6. **Lamps go down for about a minute, two or three times an hour:** flashes, a wave of light along the siphonophore, a lone lure. When they come up, something is closer than expected.
7. **Assets:** very good models are for sale for the anglerfish, vampire squid and dumbo octopus. A first set of five purchases is **£142.16**.
8. **Gaps:** a convincing giant squid, long siphonophores, comb jellies, the filament-covered fanfin angler. All four rest on one tool: chains of points simulated in Python and drawn as tubes.
9. **Thick glass:** a dark rounded edge with a thin blue-green line of caught light, slight smearing in the corners, a clear centre. About 8% of the picture.
10. **Hardest: the giant squid's arms.** First test: one anglerfish, lamps, haze and snow, side by side with MBARI film on the TV.

---

## 1. What the real footage looks like

I looked at frames and thumbnails, not whole films.

| Footage | What is in the picture (V) | Take from it |
|---|---|---|
| MBARI anglerfish `QK3sEIINkEM`, `VqPMP9X-89o` | Black fish hanging head-down or level on even slate blue, a silhouette **darker than the water**; pale lure, see-through fins, slow tail | Silhouette first, detail second. Water (31,65,85) and about (20,32,46) |
| Fanfin angler `anDIlMVgNwk` | Body rolling slowly, dozens of filaments several body lengths long, each with bright points; water (11,31,53) to (21,47,71) | The strongest anglerfish picture there is |
| NHK and Discovery giant squid `jCWop491Q9Y` | Gold-bronze body, silver-white arms on dark blue, hanging head-down on the bait, arms curling and splaying | Metallic skin, constant arm movement |
| Medusa squid films `Lqim34DvCrs`, `jM52qGuNiyw` | A dim pale tube at the edge for about 8 s, then arms burst open onto the lure; gone by about 25 s | The approach is the thrill |
| Vampire squid `5J8eTT8xvaQ`, `UgR6yAffsZg` | Maroon, blue eye, cloak-like web, small fins paddling, slow crossing | Slow is fine when the animal is odd |
| Woolly siphonophore `lp4UNEvxoWo`; Ningaloo spiral `rm8oit09pGs` | Cream-orange frilled rope with glass bells at one end; vast coil on (38,82,157) blue | Scale comes from not seeing all of it |
| Gulper eel `iT_EMKl2A3Y` | Head blown up like a black balloon, whip tail | One surprise: it deflates and swims off |
| Sixgill shark `iy_26C-2gSs` | Shark filling the window, lamps blowing out white, silt | Big animals only partly in view |
| Magnapinna `OpSYNyRMBuo` | Small body, 8 to 10 threads trailing for metres, with "elbows" | A cheap, unforgettable rarity |
| Colossal squid `lzPoG9H8Hlo` | Water (6,9,18) | Near-black is the least attractive ground |
| Dumbo octopus `VKe--6--JTs` | A second vehicle's lamps make a dome of blue light | **This is our lighting plan** |

- Snow is mostly small, sharp and sparse, plus a few big soft spots close to the glass. The best shots have an even glow with **no hard-edged cone** (V).
- In the 2012 Triton dive the crew switched the main lamps on, expected to lose the squid, and it went on feeding from tied bait for 18 minutes, its skin shifting between gold and silver (V, [Nature](https://www.nature.com/articles/nature.2013.12202)). So a squid staying in our lamplight is honest.
- The 2019 juvenile, at least 3 to 3.7 m long, stalked the electronic jellyfish, attacked and left (V, [NOAA log](https://oceanexplorer.noaa.gov/explorations/19biolum/logs/jun20/jun20.html)).

## 2. Lamps and water

**The sum.** I computed single-scattered lamplight on the CPU: water absorption about 0.22, 0.05 and 0.012 per metre for red, green, blue; scattering 0.10 per metre; the picture exposed so that a white card at 3 m sits at 30% (V as arithmetic; the water figures are G). Pictures: `/tmp/claude-1000/s/149038344333/scratchpad/deep/ref/lamps2.png` (temporary).

| Set-up | Water, mid-right of frame | Verdict |
|---|---|---|
| Two lamps on the sphere | (2,5,6) | Black, lifeless |
| Same, camera 12 times more open | (19,35,40) | Grey fog; pale animals nearly blow out |
| Haze raised 8 times | (20,36,42) | Same grey; animals fade into it |
| Sphere lamps plus a mast lamp out of frame | (8,32,42) | Good blue gradient |
| **Same, haze raised 3 times** | **(20,58,73)**, falling to (7,20,26) in the far corner | **The look.** Warm animal near, blue shapes behind |
| Mast lamp alone, exposure following it | (54,141,169) | Too bright at that exposure, but shows the clean silhouette |

**Rig to build (G, starting values).**

| Lamp | Place, metres from glass centre | Beam | Colour | Job |
|---|---|---|---|---|
| Key | 1.8 left, 1.1 up, at the glass | 36 degrees to half brightness, crossing ahead at about 3.5 m | 5600 K | Colour and shape on near animals |
| Fill | 1.7 right, 0.7 down | the same, 0.3 of the key | 4500 K | Opens the shadows; lights arms from below |
| Mast | 6.5 right, 4.2 up, 9 out | 70 degrees, aimed across | 5600 K, blue by the time it arrives | The glow, the silhouettes, the depth |

- **Keep lamps wide of the eye.** Light scattered in the shared space in front of the lens is what washes a picture out; moving the lamp away cuts it (V, [SubC lighting guide](https://www.subcimaging.com/case-studies/a-guide-to-subsea-lighting); DeepSea Power & Light says the same, R). It also stops near specks glaring.
- Real lamps: SeaLite 10,000 lm, 5000 to 6500 K or 2600 to 3700 K, beams 35, 75 and 115 degrees (V, [maker's page](https://www.deepsea.com/portfolio-items/led-sealite/)).
- **Colour is depth.** Cream, maroon and bronze within about 3 m; blue-green by 6 m; a blue-grey shape beyond. Red must die with distance from the **lamp** as well as from the eye. This one rule does most of the work.
- **Target levels:** most water at codes 30 to 85, darkest corner 8 to 20, animals to 200, only specks and wet highlights above.
- **Slow life in the light:** the mast lamp drifts 2 to 3 degrees over a minute, as if in a current. Every 10 to 20 min the key swings a few degrees and settles, sometimes onto something. No flicker (G).
- **Snow:** keep the reef's card system, lit by the lamps rather than the sun. Fall about 1 mm/s, plus one shared slow current. Three kinds: fine specks; 2 to 10 mm fluffy clumps with trailing threads; one to three large soft ones near the glass (G). Animals push it aside as they pass.

**No seabed.** Open water on all sides is cheaper and stranger, and an animal can come from below. A later version can have one.

## 3. Cast

Sizes and behaviour from the sources; frequencies are G. "Near" is the closest pass to the glass.

| Animal | Size | Movement | Stay | How often | Near |
|---|---|---|---|---|---|
| Comb jellies (*Bolinopsis*, *Beroe*, bloody-belly *Lampocteis*, to 16 cm, V MBARI) | 8 to 16 cm | Under 2 cm/s (G); rainbow waves down 8 comb rows, seen only by lamplight | 2 to 6 min | 1 to 4 always | 0.3 m |
| Siphonophore *Nanomia* | 20 to 40 cm (G) | Cruises 65 mm/s, escapes at 157 mm/s (V, [PMC6784285](https://pmc.ncbi.nlm.nih.gov/articles/PMC6784285/)) | 1 to 3 min | Every few min | 0.4 m |
| Long siphonophore (*Apolemia* 5 m or more, 600 to 1,800 m, V MBARI; *Praya*) | 8 to 30 m | Drifts; slow coil and zig-zag | 5 to 15 min, only partly seen | 1 to 2 an hour | 1 m |
| Lanternfish | 5 to 8 cm (G) | Hang head-up or head-down, tip and dart; 10 to 30 cm/s when migrating (R) | Loose groups of 10 to 40 | Most of the time, mid-distance | 0.5 m |
| **Anglerfish** | 10 to 30 cm | Drifts at any angle, sculls, bursts, then hangs again | 2 to 6 min | 2 an hour, one of them as silhouette only | 0.4 m |
| **Fanfin angler** | Fist-sized body (R), filaments several times longer | Slow roll, filaments spread | 3 to 8 min | Every 2 to 3 hours | 0.5 m |
| Vampire squid | to 30 cm (V, MBARI) | Fins paddle; feeds with two sticky threads; turns its web inside out | 1 to 3 min | 1 an hour | 0.5 m |
| Dumbo octopus | 20 to 40 cm (G) | Ear fins 7 to 16 beats a minute in a relative, *Cirroteuthis*; drifts under a spread web, usually mantle-down (V, [PMC10291714](https://pmc.ncbi.nlm.nih.gov/articles/PMC10291714/)) | 2 to 4 min | 1 an hour | 0.4 m |
| Gulper eel | 0.6 to 0.8 m (G) | Balloons, then deflates and wriggles off | 1 to 2 min | Every 2 hours | 0.8 m |
| **Giant squid** | Body and arms to 5 m, tentacles to 12 or 13 m, eye to 27 cm (V, Wikipedia) | Hangs angled down, fins rippling; arms flare; jets backwards | Glimpse 10 to 25 s; visit 1 to 3 min | Glimpse about hourly; visit within the first 2 h of an evening, then about every 3 h | 0.5 m (eye or an arm) |
| Sixgill shark | 3.3 to 4.6 m in the study (V, [PLoS ONE](https://doi.org/10.1371/journal.pone.0127667)) | Slow, heavy, never hurries | 20 to 60 s | Every 2 hours | 1 m |
| *Magnapinna* | Threads of several metres | Hangs still, threads down | 2 to 4 min | Once in several evenings | 3 m |
| Dana octopus squid | about 2 m (G) | Attacks at 2 to 2.5 m/s, flashing its arm-tip lights (V, [abstract](https://doi.org/10.1098/rspb.2006.0236)) | 5 s | Rare, lamps down | 1.5 m |

**Isopod:** the free scan is superb, but the animal needs a floor. Leave it out until there is one. **Sixgill:** yes; it is the easiest large animal to do well and shares the big tank's shark work.

**Anglerfish, from a 2026 study of ROV film** (V, [Bergman and others](https://nora.nerc.ac.uk/id/eprint/542900/)):
- Mostly drifting, sculling and short bursts. One fish's bursts lasted 13 to 453 s and its drifts 12 to 164 s. Many hang vertically; *Gigantactis* drifts upside down.
- Most keep the rod folded back while swimming. A lure swing took 0.23 to 0.56 s.
- **Their light is too dim to see under lamps.** The bright lure on film is reflected lamplight. One stayed lit when the main lamps were briefly off. So: pale lure with lamps up, glowing lure with lamps down.

**Scale.** With the eye 1.50 m behind the glass and a 58 degree view, at 2560 px across (V, computed):

| Distance beyond glass | Width seen | 20 cm animal |
|---|---|---|
| 0.3 m | 2.0 m | 257 px |
| 1 m | 2.8 m | 185 px |
| 4 m | 6.1 m | 84 px |
| 8 m | 10.5 m | 49 px |

So small animals need close passes, and a whole giant squid fits only at 4 m or more, where the water has turned it blue. **Its best moments are partial:** the eye at 0.6 m is about 300 px wide. Start at world scale 1.0. Try 0.75 too: a flat window under water makes things look about a third nearer anyway.

## 4. Entrances, exits and the hour

**Rules.**
1. Nothing appears or vanishes in the light. Animals start outside the beams or beyond 12 m, using the reef's existing check of what the windows can see (`window.py`).
2. **Three stages:** a hint (dim streak, a shadow across the mast glow, an eye-shine), then a shape, then colour. 10 to 30 s in total, except the squid's lunge.
3. Two in three visits never come closer than 2 m. A full close-up stays worth something.
4. Other life reacts first. Lanternfish turn and scatter about 3 s before something big shows.
5. One big event at a time, with at least 60 s of calm after it. `programme.py` already works this way.
6. Exits differ: sinking, jetting, turning edge-on, or simply passing out of the beam.

**A sample hour (G).**

| Minute | Event |
|---|---|
| 0 | Comb jelly near, lanternfish in the blue, snow |
| 4 | *Nanomia* crosses |
| 9 | Anglerfish as a silhouette in the mast glow; it doesn't come in |
| 16 | **Lamps down, 60 s.** Sparks, then a blue wave runs along a siphonophore |
| 17 | Lamps up: the siphonophore is 1 m away and goes on for eight minutes |
| 27 | Dumbo octopus, close |
| 34 | Lanternfish scatter. A pale streak at the edge; nothing follows |
| 41 | **Anglerfish in full light,** four minutes |
| 50 | **Lamps down.** One small steady light, moving |
| 52 | Lamps up. **Giant squid: arms open, an eye passes, gone in 20 s** |
| 57 | Calm; bloody-belly comb jelly |

The clocks are random and seeded per evening. Remember the last few evenings so that the rarities rotate. If nobody has seen a full squid visit in two hours, the next slot is one.

**Lamps down.**
- Real crews do this: with everything off "the light show begins" (V, [Scientific American](https://www.scientificamerican.com/article/submersibles-peer-into-the-greatest-living-light-show-on-earth-video/), on Edith Widder's dives).
- Dim over 6 s to about 5% on the sphere and 10 to 15% on the mast, so the water stays deep navy, codes 8 to 20, and shapes still show. Hold 40 to 90 s. Come back over 3 s.
- Flashes are blue, about 450 to 500 nm (R):

| Flash | Timing |
|---|---|
| Single spark in the snow | 0.1 to 0.5 s; 5 to 15 in a minute (G, far above nature's rate) |
| *Atolla* jelly alarm | A ring of light running round the bell for several seconds (R) |
| Lanternfish tail | Under 0.4 s (R) |
| Siphonophore | A wave along the colony over 2 to 4 s (G) |
| Vampire squid | Glowing arm tips, then a cloud of sparks (R) |
| Anglerfish lure | Steady or slowly pulsing, with a faint glow on its own teeth (G) |

- A flash lights the haze and the animal, not just itself. Specks stirred by a passing body may spark, so an unseen animal draws its own outline. **That may be the best trick in the view** (G).

## 5. Assets

Pictures looked at on the listing pages. Fab prices are Personal / Professional, before any VAT, seen 23 Dec 2026.

**Buy first, £142.16 Personal**

| Animal | Listing | Price | State | Verdict |
|---|---|---|---|---|
| Anglerfish | PaleoZen, Fab `9a81f172-2ed5-40d6-97e9-b5683cb2b6a5` | £39.06 / £140.65 | Rigged, poses but **no swim clip**; 13,581 polygons, 8K textures; FBX and .blend | **Excellent.** Wrinkled skin, thin fins, real lure. Hero for close-ups |
| Five animals: angler, gulper eel, giant isopod, sea pig, blobfish type | EosSpirit, Fab `15aac6f8-ee41-4a14-b4e8-2a62d606341a` | £17.96 / £39.06 | Rigged, with idle, forward and turn clips; FBX | Good at mid-distance. Best value. Gulper's mouth is closed |
| Vampire squid | Nestaeric, Fab `2449194e-a3b7-4908-aace-fba2d65f28f4` | £28.12 / £42.19 | Rigged; FBX, GLB, .blend | **Excellent,** close to MBARI film |
| Dumbo octopus | Nestaeric, Fab `00f66196-f881-4f03-9567-813b51972ac8` | £33.59 / £50.78 | 13 animations | **Excellent** |
| Giant squid | Etherion, Fab `b2811e4f-6ca4-4873-8d45-498b9461c48a` | £23.43 / £46.87 | Rigged, swim clip; 11,500 vertices, 4K; FBX, GLB | Right proportions, **wrong skin**: plastic and red. Body only, repainted |

**Buy later**

| Animal | Listing | Price | Verdict |
|---|---|---|---|
| Colossal squid | Nestaeric `dfdcd60c-1e15-4b12-93e0-4098b442a31b` | £28.12 / £42.19 | Very good skin and suckers. The best source for the giant's skin and arms, and a rare guest itself |
| Strawberry squid | Nestaeric `15e9e2fa-e894-4e48-b419-2fe9c5530648` | £28.12 | Excellent; 16 animations; a good extra visitor |
| Lanternfish | Ali 3D `57786209-3320-4213-8738-3c95b16f3be7` | £3.89 / £7.02 | Still model; good light spots; eye too big and white. Fine at 60 to 120 px |

**Free, on Sketchfab (downloads need an account token)**

| Animal | uid | Licence | Verdict |
|---|---|---|---|
| Sixgill shark | `a22566eb500e4e75ba75b15392e28162`; animated `28fc7788d5ef4041b03e18aeb4cc6145` | CC BY | First: good shape, still. Second: plain, fine far off |
| Deep Sea Monsters Pack (goblin shark, viperfish, angler, gulper type) | `a255e831214845e98070d687456eb09b` | CC BY | Surprisingly real; 3 animations. **Best free start** |
| *Neoscopelus*, lanternfish relative | `3060eb2ab3724241aa0974c4f0860f2a` | CC0 | Real scan; body for our own lanternfish |
| *Nanomia* siphonophore, MBARI | `bf0b8d2378914a66a2e1f94f63d63543` | CC BY | Real shapes to split into repeating units |
| *Apolemia*, MBARI | `7c25c69d83604e12b34c96f515aecaf2` | BY-NC-SA | Reference for shape; mind the licence |
| *Aulacoctena* comb jelly, MBARI | `556bf237e52049db91647e5be78de2a7` | CC BY | Shape reference |
| Gulper eel, mouth open | `fbae0106acab48f4869141df9d8c37da` | CC BY | Right anatomy, no textures; for the balloon pose |
| Giant isopod | `3979c291d1f9454c90851efe291eab60` | CC0 | Superb scan, unused without a floor |

**Rejected after looking:** every free giant squid; Goblin Shark `803424bd`; Comb Jelly `057d5bb7`; low-poly deep-sea pack `f4dd8148`; AI-made *Praya* `523324bf`.

**Built by script**

| Gap | Route |
|---|---|
| **Giant squid** | Etherion's body, fins and head. Remove its arms; draw 8 arms and 2 tentacles as tubes on simulated curves. Skin: real squid scans (CC0, ffishAsia) and the colossal squid's normal map, recoloured silver to bronze. A separate, detailed eye |
| **Long siphonophore** | One simulated line; three or four unit shapes repeated along it (glass bells, frilled units, threads), each turned and scaled a little differently |
| **Comb jellies** | Script-made lobed body, thin clear shell, bright gut, 8 comb rows. Rainbow from the angle between lamp and eye with a phase wave running down the rows |
| **Fanfin angler** | PaleoZen body scaled down and darkened, plus about 60 filaments with bright points |
| **Gulper's balloon** | A second shape of the same mesh, blended in |

## 6. Motion

**What the 32-byte record can't carry:** arm shapes, a chain, jaw, lure angle, separate fins, skin colour, web spread, or where and when a flash happens. Two additions cover it, both close to what the neighbouring notes propose:

| Addition | Used by | Size |
|---|---|---|
| **Record tail** (`engine-and-tank-optics.md`), up to 16 numbers | Angler: jaw, rod two ways, lure bend, two side fins, tail bend two ways, belly. Vampire squid and dumbo: fins, web spread, curl, colour | up to 32 bytes an animal |
| **Strands** (points relative to the body, now and previous) | Squid 288 points, fanfin 720, siphonophore 300 | 1.7, 4.3 and 1.8 KB a tick |
| **Flash event** | Place or strand position, colour, size, duration, speed of spread | about 32 bytes, now and then |

- **Siphonophores, filaments and trailing tentacles** are passive: towed chains, where each point keeps its distance and otherwise stays with the water. `jellies.md` timed 560 such strands at 1.4 ms.
- **Squid arms are muscle, so a towed chain alone will look dead.** Drive each arm by its curl: a base direction, a curl along its length, a slow travelling wave, and a shared pose (streamlined, relaxed, flared, gripping). Add lag from the water, plus each arm's own small delay. 24 points an arm, 48 a tentacle.
- **Sequence for a lunge:** drift in tail-first or side-on with arms closed; stop; turn; arms open in 0.3 to 0.5 s; hold; arms fold in one after another; jet away. Tentacle strikes in a small squid take 20 to 40 ms (V, [Kier and van Leeuwen](https://doi.org/10.1242/jeb.200.1.41)); slow ours to 0.1 to 0.2 s so that 60 fps shows it (G).
- **Always moving:** fins ripple, the mantle breathes every 3 to 6 s, arm tips curl even at rest (G). Skin flickers between gold and silver over 1 to 3 s.
- **Bought animals:** play their clips where good. PaleoZen's angler needs the tail numbers, or a few posed bones sent from Python (the "poseable" component, `engine-and-tank-optics.md`).
- **Contact:** an arm laid on the glass needs only the rule that no point goes nearer than its own thickness. Save it for the rarest visit.

## 7. Unreal 5.9

- **Spot lamps in volumetric fog work, with animals casting shadows through the beam** (V, `VolumetricFog.cpp`, `r.VolumetricFog.InjectShadowedLightsSeparately`, on by default). Each shadowed lamp costs an extra pass.
- **The engine doesn't dim lamplight on its way through the water** (V, `VolumetricFog.usf`, `InjectShadowedLocalLightCommon`: only distance, cone, shadow and scattering angle). Left alone, beams reach too far and never turn blue. That is the main fake look.
- **Cure:** `water_volume.hlsl` already returns a scattering colour for every cell of fog. Multiply it by the loss from the lamp to that cell. Do the same on the animals. One colour can't be right for three lamps at once, so bake the mast's long-distance blue into its own lamp colour and correct per pixel for the sphere's lamps.
- **Settings to start with (G):** key and mast cast shadows, fill doesn't; fog cells 12 px by 96 deep; `r.VolumetricFog.LightSoftFading 1` against crawling beam edges; no sun, sky or reef lighting.
- **Not MegaLights:** it needs hardware ray tracing, which we have off.
- **New controls needed:** `set` has sun, sky and fog but **no lamp path** (V). Add aim, brightness, colour and cone for three lamps. Snow, caustic and depth shading are written for the sun and need a lamp version.
- **Poster:** the present test for a usable poster frame (mean 24, spread 6) could reject a lamps-down frame. Take posters only with lamps up.
- **Cost: not measured.** The neighbour's figure for fog at 12 by 96 is about 1.4 ms at 1080p on the laptop. With no reef, sun or bounce light this should be lighter than the reef (G).
- **Fallback, in order:** drop the key's fog shadow; then coarser fog; then compute the glow from the three lamps directly in the water shader, which costs little but loses shadow shafts.

## 8. The bathosphere's window

**Real ones (V, pictures looked at).**
- **Alvin from inside, underwater** ([WWU dive diary](https://wp.wwu.edu/arellanolab/?p=1346)): a crisp disc of bright teal, a black band, then a **thin blue-green crescent of caught light**, stronger on one side. All else is black. This is the picture to copy.
- Other frames from the same dive show the rim as a soft black curve cutting one corner, and detail **smearing outwards near the edges** while the centre stays sharp.
- **Alvin from outside** ([WHOI](https://www.whoi.edu/ocean-learning-hub/multimedia/sphere-with-a-view)): the cone-shaped side of the window glows pale blue-white.
- Alvin's larger windows are 7 inches across inside and 17 outside (V, [WHOI](https://www.whoi.edu/oceanus/feature/alvin-viewport/)). With sides at 45 degrees that means about 5 inches thick. Beebe's 1930s bathysphere had 3-inch fused quartz (R).
- Muraka and Manta underwater rooms: slim dark frames, blue light spilling into a dim room, and batfish gathered at Manta's lit windows. The Under restaurant in Norway has 10 to 11 inches of acrylic (R, sources differ).

**What thick glass does, and what to show**

| Effect | Real size | Show |
|---|---|---|
| Light caught in the rim | Obvious in the Alvin photo | **Yes, the main cue.** 3 to 5 px, soft, blue-green, brighter towards the mast lamp |
| Black band between picture and rim | Obvious | Yes, about 10 px |
| Smearing near the edge | Visible in the outer part | Yes, outermost 6% only; at most 6 px |
| Colour fringing | About 7 px between red and blue at the side edges for distant things (V, computed with approximate values) | 2 to 3 px, same outer strip |
| Tint | Acrylic is almost clear | Only in the rim line |
| Reflection of the cabin | About 4% of whatever is behind you (V, computed) | **Off by default.** The TV already reflects the real room. Try one very faint warm instrument glow in a lower corner, only while the lamps are down |
| Ghost of a lamp | About 0.01% for an ordinary lamp; matters only if one shines straight in (V, computed) | Skip, except a faint smear near the edge if the mast lamp swings our way |
| Bolts, growth, condensation, scratches | Real | **No.** They read as dirt or as props |

**Shape for a 1.66 x 0.93 m TV**

| Shape | Picture lost (V, computed) |
|---|---|
| **Deep sea: rounded rectangle, 18 cm corners, 18 mm edge** | **8%** |
| Ellipse | 21%, before any edge |
| Full circle | 56% |
| **Reef and kelp: 5 cm corners, 8 mm edge** | **3%** |

- **Drawing it cheaply:** one full-screen step at output size, after the picture is scaled up. For the rim line, read the picture just inside the edge, mirrored and blurred. Then lamps, flashes and passing animals light the rim by themselves. Expect about 0.1 to 0.2 ms (G).
- **Meeting the TV's bezel:** the outer edge falls to black, so it joins the bezel and the real one seems part of the frame. Nothing bright within 5 mm of the panel's edge. The glass has no thickness you can walk round, so keep the edge slim or the trick shows.
- **Reef and kelp:** the same step with a slim dark edge and a faint thin line of glass; no smear, no fringing, no corner darkening. That is all they need.

**Up to the glass.** Lamps do bring animals to windows (R, Manta's and Under's own lights). Two or three times an hour something small comes within 20 cm: a comb jelly sliding along the pane, a lanternfish turning. Rarest: a squid's arm laid on it, suckers flattening. Keep every body at least 3 cm clear except in that shot, because the picture is cut at the glass.

## 9. What would give it away

| Tell | Cure |
|---|---|
| White beams like car headlamps, sharp cones | Wide lamps, soft edges, blue with distance, mast glow |
| Everything evenly lit and coloured | Red dies with distance from the lamp; most of the cast is a shape most of the time |
| Animals fade in like slides | Enter through the edge of the light; three stages |
| Black fish drawn dark grey and shiny | Almost no reflection, thin rim only; visible because the water behind is brighter |
| Anglerfish lure like a light bulb | Reflected lamplight only, until the lamps go down |
| Red plastic squid, arms like ropes | Bronze and silver, moving highlights; muscle-driven arms, each out of step |
| Snow like falling snow or stars | Sharp and soft sizes, shared current, disturbed by animals, lit only inside the beams |
| Comb jellies glowing like neon | Rainbow only where a lamp catches the combs |
| Long siphonophore as a repeated bead string | Vary every unit; slow coils; show only part of it |
| Bands in smooth blue | Water above code 30, specks, the video chain's dither |
| A monster every few minutes | One big event at a time, near-misses, long calm |

## 10. Two screens, 4 m apart

Two windows in one hull, looking into the same water. One mast lamp between and above them serves both: it glows from the right in the left window and from the left in the right one, which ties them together at once.
- A slow animal leaves one window and reaches the other after the true delay: 4 m at 0.4 m/s is 10 s.
- **The long siphonophore can be in both windows at once.** So can a squid: arms in one, body in the other.
- Lamps go down in both together. A flash wave can run from one to the other.
- Don't put big events in both separately.
- Drawing both from finsbury's one RTX 4060 is unproven, as with every view.

## 11. What to build, in order

1. **First test: is the water right?** Three lamps, haze with lamp-distance colour, three kinds of snow, the window edge, and the PaleoZen anglerfish (or the free pack's angler). It drifts through the mast glow as a silhouette, turns, and comes into the key lamp at 0.6 m. 60 s through the real video path.
   - **Pass:** beside MBARI's `QK3sEIINkEM` on the TV, it belongs to the same world. Water at codes 30 to 85, no bands, no crawling beam edges, the fish darker than the water until the key lamp catches it.
   - **Fail:** the water looks like grey fog, or the fish looks pasted on. Fix this before any other animal.
2. **Second test: the squid's arms, before any Unreal work on it.** Python only: arms and tentacles as plain grey tubes doing approach, flare, grip and retreat, played beside the NHK and Medusa clips. If grey tubes look alive, the rest is skin and light.
3. Comb jelly and long siphonophore: regular life, and the strands message.
4. Lamps down, flashes, sparks from disturbed snow.
5. Vampire squid, dumbo, lanternfish: bought or scanned, quick.
6. Giant squid: glimpse first, full visit later.
7. Fanfin, gulper, sixgill, *Magnapinna*.

**Hardest problem:** the giant squid close up. No model on sale is good enough, and arms, skin and timing must all be right at once. The glimpse needs perhaps a third of that work and gives most of the thrill (G), so build it first.

## 12. Why someone keeps watching

- **Ten seconds:** blue light from somewhere out of sight, snow drifting, a comb jelly throwing colours.
- **Ten minutes:** a shape that never quite came in.
- **An hour:** two lamps-down spells, an anglerfish, and probably something with arms.
- **Tenth evening:** still waiting for the fanfin, or the arm on the glass.

## 13. Not found or not checked

- Triton and Alvin lamp specifications; swimming speeds for the vampire squid, gulper eel and dumbo octopus; a first-hand source for lanternfish posture.
- Whether animals are known to flash back when the lamps go off. Often said; I found no source.
- The sixgill's swimming speed is plotted in the paper; I did not read the values off.
- Sketchfab, Wikipedia and several sites began refusing requests, so I stopped there. The dramatic open-mouthed gulper eel on Fab (`70262c92-4fbc-4bf2-8be9-bef24177a399`, $30.99) was seen in search only; its page would not open.
- No model was downloaded, and nothing was run in Unreal. All purchases need the owner's say-so.

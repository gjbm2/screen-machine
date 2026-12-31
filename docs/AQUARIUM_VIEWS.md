# Aquarium views: the build list

The places the Aquarium mode can show. How the machinery works is in `docs/AQUARIUM.md`; this file says what we build with it, in
what order, and what each one needs.

**The rule (owner, 23 Dec 2026): each view we build is seriously good.**

A view is a place seen through a fixed window. The camera never moves.

**Indoor tanks look like real tanks (owner, 23 Dec 2026).** You can see it is a container: walls and corners, the lamps, the water's surface, the
edge of the glass. The TV should read as a window into a real space, not a screen. This covers the living-room reef tank, jellyfish, planted
tank, big tank, goldfish, cichlids, terrarium and penguins.

**The screen IS the front glass of the tank (owner, 24 Dec 2026).** "We shouldn't show a PICTURE OF A TANK, the face of the screen should BE the
front face of the tank." The tank's front pane and the TV's picture are the same rectangle, edge to edge: 1.65 x 0.93 m at life size. Nothing in front of or around the glass is ever
drawn: no rim, frame, hood, stand, shelf, lamp hanging above, wall behind the tank or drawn green glass edge. What makes it a container is what is
*behind* the glass: the two end walls running back from the screen's edges, the back wall and its corners, the bed meeting the glass at the bottom, the
underside of the water's surface along the top, and the lamps' light coming down through it. (An earlier reading, "a tank must be smaller than the TV for its walls
to show", was wrong: see the next rule's numbers.)

**Indoor tanks are seen by somebody standing in front of the screen, not from the room's centre (owner, 24 Dec 2026).** Each TV has its own eye: square to the middle of its glass, 1.5 m
back, at a standing eye's 1.6 m (the TVs' middles hang at 1.665 m): `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`. In a tank 0.6 m deep both end walls then show alike, about 12 % of the
picture each, the surface from below about 13 % and the bed about 10 %. (1.5 m is our choice; "standing in front of the screen" is the owner's.) Outdoor views keep the room's eye.
Live, the scene's record (`aquarium/exhibits/<name>.yaml`) says the same: `eye_back: 1.5`, `eye_drop: 0.065`, `eye_strength: 0.0`.

**Outdoor views look out of a secret underwater house (owner, 23 Dec 2026).** The room is under the sea and the TV is its portal window: the reef, kelp
forest and deep sea are seen from inside. Keep it light (owner): a hint of a window, not a piece of scenery.
The deep sea is the exception: it is a bathosphere, so its thick glass should show.

**To start one of these: `docs/AQUARIUM_NEW_SCENE.md`** (what is shared, what is missing, how to work beside the reef).

## Where this stands, 23 Dec 2026

The work moved to PC22 that evening. This covers the list of views and its research; the reef and the machinery have their own notes.

**Where it stands**
- Eleven views agreed, each with a brief in section 3 and a full note in `research_notes/Aquarium views/`. Read `gaps-and-answers.md` there first: it settles
  where the older notes disagree. The terrarium and penguin notes came after it.
- The reef is live on PC22 (`aquarium/handover/README.md`). Nothing else has been drawn in Unreal. Success rates and frame times in the notes are estimates, and most models were judged from their listing pictures.
- The small proofs worth keeping are in `research_notes/Aquarium views/prototypes/`, with a README.
- No research is running and nothing is half finished.

**Not in git**
- The owner's penguin picture: `OneDrive\Private\penguins-london-zoo-window.png` (there on PC22). It has somebody's child in it, so never commit it.
- Unreal, the models and textures: PC22's workspace, `host.aquarium_workspace`.

**How the owner wants this done**
- They decide what is on the list and in what order. Recommend, mark it undecided, and don't act on it as if it were settled.
- Each view must be seriously good. Make our own models from references first; propose a purchase only with our best attempt, the bought one and a real photo side by side.
- Short, plain replies. If a step needs them, do all you can first, then ask once, completely. Don't open browser windows on their desktop.

**Waiting for the owner:** section 2, and the penguins' two choices in their brief. Not urgent.

**Next:** the first item of section 4, at the real TVs. Most of the second is done.

## 1. The list, as agreed with the owner on 23 Dec 2026

Only the owner changes this section. It began as 14 views; the owner agreed the merges the same day.

| View | What you see | Took in |
|---|---|---|
| Coral reef (`reef`), **in build** | Sunlit shallows, mixed reef fish, sun shafts; and the same reef at night, with an octopus and lionfish | Night reef |
| Living-room reef tank (`home-reef`) | Live rock, corals glowing under blue-white LEDs, clownfish in an anemone, tangs, shrimps, seahorses, a mandarin fish | Macro reef |
| Jellyfish (`jellies`), **started 23 Dec** | Dark water and black light: glowing jellies moving through it with tiny bright particles, no backdrop (owner, 23 Dec, evening; it was "moon jellies drifting, lamps slowly changing colour") | |
| Planted tank (`planted`) | Driftwood, moss, a carpet of green, a shoal of neon tetras; and a second version with big discus or angelfish | Discus tank |
| Big tank (`big-tank`) | A giant window onto rays, sharks and shoals, sharks passing overhead; now and then a bait ball and an attack | Public hall, shark tunnel, bait ball |
| Kelp forest (`kelp`) | Tall swaying fronds, green-gold light from above, a seal now and then | |
| Deep sea (`deep-sea`) | Looking out of a deep-sea sphere with powerful lights into murky water. Comb jellies, siphonophores, lanternfish; from time to time an anglerfish or a giant squid. Murky and intriguing, not literally black | |
| Goldfish tank (`goldfish`) | Fancy goldfish, gravel, a few plants, perhaps a sunken castle | |
| African cichlid tank (`cichlid`) | Pale stacked rock, dozens of electric blue and yellow fish, always squabbling | |
| Terrarium (`terrarium`), the owner's idea, "perhaps" | A built enclosure, as in a good zoo, that visibly is a container: walls, lamps, a pool over about the bottom third, land and plants above. Turtles, snakes and the like. It should read as a window into a real space, not a screen. Inside, it can be dressed as a riverbank | |
| Penguins (`penguins`), added by the owner 23 Dec | The underwater window of a zoo's penguin pool. The reference is London Zoo's: a big round window set deep in dark rock, a thick pale rim, bright turquoise water, a pale sloping floor, the rippling surface seen from below, a penguin gliding past. Nobody in front of it | |
| **Open ocean** (`open-ocean`), added by the owner 24 Dec | Open sea with no floor in sight: a VERY large school of small silver fish under a bright, clearly visible surface, with strong sunlight and moving light on their backs. The school's own behaviour is the wonder: it folds, opens and flashes in waves nobody drew. Sharks sweep past now and then | |

Order: coral reef, then **jellyfish next** (owner, 23 Dec, evening: "they're harder, which is why I want to bottom that out"). Before that the order was reef, living-room reef tank,
jellyfish, planted tank, big tank. A third scene is about to start in its own session; the owner has not yet said which. The rest are not placed.

### Which screen sees what (owner, 23 Dec 2026)

**One space, many windows:** reef, kelp forest, deep sea, open ocean. Every screen looks into the same physical place from its own position in the room, so an
animal leaves one screen and arrives on the next. This already works from the room's recorded screen positions (`aquarium/service/views.py`).

**A tank per screen:** living-room reef tank, planted tank, goldfish, cichlids, terrarium. Each screen has its own enclosure. **No two screens
ever show the same layout**; two variations on one theme are fine.

Proposed, to be confirmed as each is built:
- The big tank is one space with several windows, and so is the penguin pool. The jellyfish, now dark and without walls, would be one space too.
- A tank view is a theme (materials, lamps, species) plus one layout per enclosure (rocks, wood, planting, which animals and how many, its own events).
  For example: planted with tetras on one screen, discus among roots on the other.
- A screen keeps its enclosure for good, so the north tank is always the north tank and its animals live there. Which screen has which is set in the deployment;
  a new screen takes the next unused layout, never a repeat.
- All the enclosures of a view stand in one 3D world, well apart. One engine draws every screen and holds one world at a time, and they share assets
  and one lamp clock.

## 2. Recommended, NOT DECIDED: for the owner

From the review and the research of 23 Dec 2026.

- **Order:** reef, cichlids, jellyfish, planted (discus and roots first, then green), big tank, deep sea, living-room reef tank, goldfish, kelp, terrarium.
  Two changes from the owner's: cichlids second, because opaque fish, bare rock and bright light prove the tank itself with the least new art; and the
  living-room reef tank waits until its anemone passes a test, then comes back to fourth.
- **Cichlids: keep.** The review said drop, for want of models and too much chasing. The research found our own fish generator makes promising ones (recognisable, not yet convincing), and that real
  chasing scales to about 7 a minute across 30 fish, with grazing the rest of the time.
- **Kelp seal: keep, as a shape passing at 4 m or more,** added after the forest works. Close to the glass is much harder.
- **Living-room reef tank:** two layouts, one for each screen. Anemone, clownfish, tangs and shrimps in one; seahorses and the mandarin fish in the other, because
  seahorses are not kept with anemones.
- **Big tank:** the TV close to the glass, with one acrylic joint and a strip of floor in view, and no people.
- **Sand flat with garden eels:** a corner of the reef, not a view of its own.

## 3. Briefs

Each view has a first test. If it fails twice, stop and rethink before building more. Nothing below has been run in Unreal, and every model was judged from its
listing pictures only. Full research, sources and asset ids: `research_notes/Aquarium views/`. **Read `gaps-and-answers.md` there first:** it settles where the notes
disagree, and several were written before the owner's rules on tanks and windows.

### `reef`: day, dusk and night (`home-reef-and-night.md`, `night-macro-deep-and-seal.md`)
- **Assets:** the day cast in build. Night adds a lionfish (free scan, or £15.62), a moray, and an octopus (£33.59, wrong species, needs repainting).
- **Logic:** a clock; fish going to shelter and sleeping; the lionfish hunting; sparks only where something moves.
- **Engine:** sun, caustics and shafts moving together; corals glow only under a blue lamp, not by moonlight; bones for the octopus.
- **Hardest:** living coral surfaces, then the octopus's arms on real rock.
- **First test:** five stills from day to moonlight on a real TV, room lit and dark.

#### Rare visitors from above: the owner's ideas, 23 Dec 2026, none decided
"a speed boat or jetski or fishing boat that is seen in the water (physically beliveable turbulence in water surface etc.)"; "a pearl fisher"; "a scuba diver". Their bar: "each would need to be _very good_ and
persuasively relaistic in order to include. tbd whether can meet that bar. each woudl be quite occasional/surprising."

**The rule:** each gets one test clip, seen by the owner beside real footage. It goes in only if they say so. Nothing below has been tried or researched yet.

What the windows allow (computed 23 Dec from `views.windows()`; the surface is at y 3.0, 4.2 m above the sand): the top edge of the picture meets the surface 5 to 7 m behind the glass. A 6 m hull side-on fills about half the
picture's width at 9 m, where a quarter of its green and blue contrast is left, and 40% at 13 m, where a sixth is. So a hull is a soft, shaded shape, never a detailed one. A person with fins is about a third as long.

1. **Boat: being tried** (owner, 23 Dec: "so let's try the boat. I think a fishing boat is less stressful (and this isn't meant to be a stressful scene). it can hang around for a bit, then potter off. the important thing is
   that it's realistic and the water behaves as you'd expect"). A small displacement boat of 5 to 6 m that potters in, drifts and bobs for some minutes, and potters off. No speed boat, no jetski.
   **The optics:** our windows see the surface at 13 to 22 degrees above level, and the sky shows only above 41 degrees (Snell's window). So nothing above the waterline is ever seen. What is seen is the wet hull, its upside-down double in the
   mirror of the surface, broken by the waves, and its shade. What makes or breaks it is the water: small rings from the bobbing hull, then prop wash, a bubble trail and slow waves as it leaves (at 2 m/s, 2.6 m long), its shadow and a gap in the
   sunbeams going over the reef. The new sea is made of repeating tiles, so this needs a map of its own, not repeating, added to the surface's height, slope and foam and to the caustics. *First test:* the disturbed water alone, from below, without the boat.
2. **Scuba diver: second.** Mask, regulator and suit hide the face and skin, and bubbles carry much of the realism. The risk is the body: slow fin kicks, weight, trim, trailing hoses. Needs bones, which the plug-in cannot draw yet. Passing at 5 m or more, never close.
   *First test:* the bubbles, then a silhouette clip at 8 m, moving from real footage or motion capture.
3. **Pearl fisher (a free diver): last.** The most beautiful of the three and the hardest: bare skin, hair, a face, and a swimmer's grace, which everyone can judge. Best chance: seen from below, coming down out of the light as a silhouette, and going up again.
   Build only if the scuba diver passes, on the same body.

Then, as with the shark: minutes to hours apart, never announced, and the fish react.

### `home-reef` (`home-reef-and-night.md`, `night-macro-deep-and-seal.md`)
- **Assets:** the anemone has to be generated, and so should the clownfish be. Very good paid models of the clownfish, cleaner shrimp, seahorses and mandarin fish come to £94.51.
- **Logic:** tentacles in the flow, a clownfish pushing through them, shrimp feet and feelers, seahorses holding on.
- **Engine:** the tank shell, blue lamps with coral glow, tentacles, bones.
- **Hardest:** an anemone that looks like flesh.
- **First test:** one bubble-tip anemone and one clownfish, moving, in plain white light, beside the real clip named in the note.

### `jellies` (job note: `aquarium/handover/jellies.md`)
- **The owner's brief (23 Dec, evening; replaces the lit blue tank in `jellies.md`):** "the most compelling jelly tank I've ever seen was I think at the Boston Aquarium. It was quite dark, with
  some black light (I think) and phosphorescent jellyfish were moving within it, along with tiny particles ... it was arresting ... The models and the deformations and the fluency of the movements (and then the
  swarming/schooling) is what makes this compelling NOT any sort of backdrop". And: "real research into the jellyfish mesh ... There is lots of prior art I'm sure. We should use it."
- **What follows from it:** glowing bodies add up where they overlap, so clear bells need no sorting. No tank shell, no lit panel. Species is open until the research says.
- **Hardest:** bells and trailing arms that deform like living tissue, and a group that is worth watching.
- **First test:** the motion alone, as a clip; then a few glowing animals in Unreal on a real TV.

### `planted` (`freshwater.md`)
- **Assets:** discus from our own generator first (a paid pack with ten skins is £7.80); free roots and leaf litter; tetras from our own generator. The green version needs moss, wood and plants: generated first (paid sets are £31.25 and £69.54).
- **Logic:** discus pecking order and turning on the spot; tetras that kick and glide; plants that grow and are trimmed over weeks.
- **Engine:** the tank shell, tea-coloured water, leaves that let light through, mirrors in the water surface.
- **Hardest:** fine leaves that neither shimmer nor look plastic. Broad-leaved plants are the safe start; a fine carpet is the risk.
- **First test:** two roots, leaf litter, three discus, thirty tetras, on a real TV.

### `big-tank` (`open-water.md`, `kelp-and-school.md`, `hall-tunnel-and-bait-ball.md`)
- **Assets:** a manta, sharks, a whale shark and trevally, all free on Sketchfab. The skins and eyes need work close up.
- **Logic:** circling and gliding, a calm school of 3,000 to 5,000 sardines that opens round a shark, trevally attacking as the rare event, on a ball of 300 to 1,000 that shrinks as it is hunted.
- **Engine:** school code that handles all fish at once instead of one at a time; silver flanks; smooth blue without bands.
- **Hardest:** one large, slow animal close to the glass that reads as film.
- **First test:** one manta in empty blue water for a minute on a real TV.

### `open-ocean` (`kelp-and-school.md` part 2, `hall-tunnel-and-bait-ball.md` part C)
- **Owner, 24 Dec:** "a VERY large school of fish in open water -- with water surface clearly visible (and strong surface lighting, caustics, etc.) no seafloor visible really, and then managing a LARGE simulation of group behaviours poss. with e.g. sharks occasionally sweeping past".
  And: "a lot of the wonder is the group behaviour which means we might want quite 'cheap' fish models (so long as they scintillated, caught the light, etc. and turned in sync with naturally emerging waveforms) so we can reserve the compute for the group simulations".
- **Logic:** thousands of fish, each acting only on its neighbours, the light and what frightens it. The ripples of light come from fish copying a neighbour's roll. No drawn shape, no centre to turn round. The big tank's sharks.
- **Engine:** the cheapest fish that still flashes; the shared open water.
- **First tests:** a grey clip of the school with a shark passing through; the time to draw 5,000, 10,000 and 20,000 cheap fish. Note: `aquarium/handover/open-ocean.md`.

### `deep-sea` (`deep-sea.md`, which replaces the deep-sea parts of the other notes)
- **Assets:** excellent anglerfish, vampire squid and dumbo octopus for sale; the first set of five is £142.16. Try making the anglerfish first; the paid one is £39.06. Giant squid arms, comb jellies and siphonophores are made in code.
- **Logic:** navy water, a hidden lamp to one side, animals arriving as dark shapes; a visitor every 4 to 7 minutes, a squid glimpse about hourly; lamps down for a minute, two or three times an hour.
- **Engine:** lamps that fade and turn blue through water, strands, thick glass at the rim.
- **Hardest:** the giant squid close up.
- **First test:** three lamps, haze, drifting specks and one anglerfish, beside real submersible film on the TV.

### `goldfish` (`cichlid-goldfish-cylinder.md` part B, `freshwater.md` for fins)
- **Assets:** seven very good breeds, free on Sketchfab. The castle is easy to make in code.
- **Logic:** browsing gravel, chewing and spitting, a wobbling turn, begging.
- **Engine:** the tank shell; two extra numbers for a short tail, simulated strips for a long one.
- **Hardest:** long tails that trail and settle. Start with short-tailed breeds.
- **First test:** one ryukin browsing, turning and stopping, beside film of a real one.

### `cichlid` (`cichlid-goldfish-cylinder.md` part A)
- **Assets:** our own generator, and one good free model. The pale rounded boulders have to be made: the free stones first named are the wrong shape.
- **Logic:** each fish works its own patch, grazes, and now and then sees off a neighbour.
- **Engine:** the tank shell and nothing else new. That is why it is a good first tank.
- **Hardest:** generated fish that hold up from 1 m.
- **First test:** a rock pile, one lamp and sixteen fish, watched for ten minutes on a TV.

### `kelp` (`kelp-and-school.md`; the seal in `night-macro-deep-and-seal.md`)
- **Assets:** fronds generated from published measurements, using the corrected formulas in the note; fish and shark scans free; a spotted seal £33.59.
- **Logic:** one swell bending every plant, a shoal, a leopard shark on a rare pass, the seal rarer still.
- **Engine:** long bending stems with blades that lag behind, light glowing through the blades, no shimmer.
- **Hardest:** a frond close to the window.
- **First test:** one plant at 3 m and one frond at 1.2 m, sun behind, on a real TV. No purchases or account needed.

### `terrarium` (`terrarium.md`)
- **Picture:** a zoo enclosure dressed as an Amazon riverbank, water over the bottom third. Plain side walls, a lamp rim, a mist nozzle and a stained waterline
  on the glass make it a container. The photograph to match is named in the note.
- **Assets:** an emerald tree boa of our own, river turtles reshaped from free scans, silver dollars and tetras from our generator. Free plants and wood cover nearly
  everything else. Nothing to buy.
- **Logic:** long rests. Fish, drips, ripples and mist carry the picture; a turtle climbs out or slides in about ten times an hour; the boa wakes in the evening.
- **Engine:** air and water in one picture, with things breaking sideways where they cross the waterline; the pool's surface seen from above; bones; wetness.
- **Hardest:** a turtle climbing out of the water.
- **First test:** the empty enclosure with one log through the waterline, one lamp and one drip, beside the photograph. If the pool looks like a flat strip, stop.
- **Two screens:** the boa and turtles in one; turtles, fish and frogs in the other, with no snake.
- **Not proven:** no zoo was found keeping this boa with this turtle, though similar pairings exist.

### `penguins` (`penguins.md`)
- **Owner, 24 Dec:** "our penguin scene needs to cope with bubble trails when the animals dive in (we are below water, but their world extends above it)". The birds stand, walk and dive above the surface too; a dive drags a dense silver trail that thins, spreads and rises.
- **Picture:** a 1.10 m round window in dark sculpted rock, nearly all of it in view, only the lowest part cut off by the TV's edge. Deep pale rim with an
  orange-stained top, a pale bowl-shaped floor, a bright rippling surface. The glass is a dome, so the birds are drawn at about half life size.
- **Assets:** a Humboldt penguin of our own; the trial one is plainly a Humboldt from the side but not yet near-photoreal. Free surfaces for the pool and our own rock.
  Nothing to buy now.
- **Logic:** 24 to 30 birds, 6 to 12 in the water by day, the flock swimming together two or three times an hour, now and then one looking in at the glass. Free
  3D measurements of real swimming penguins (gentoos) drive the motion.
- **Engine:** the dome's bend, the rim and rock as a still layer, flippers bent in the shader, the surface mirror rewritten. Probably 30 frames a second.
- **Hardest:** a wet penguin beating its wings past the window 1 m away and passing for film.
- **First test:** a still of the empty window on the real TV beside the reference, with three ring sizes and two domes. If it doesn't read as a hole in a wall, fix that first.
- **Two screens:** two windows on one pool, with different scenes in front of each.
- **For the owner:** how round the dome is and how big the ring; and whether the pool is lively in the evening or nearly empty at night, as real ones are.

The owner's reference picture is `OneDrive\Private\penguins-london-zoo-window.png`. It is somebody's photo with a child in it, so it stays out of git.

## 4. Shared work, in order

1. **A session at the real TVs** with test clips: dark blue, moonlight, amber, blinking dots, life-size stills. The panel is 1.65 x 0.93 m (74.5 inch viewable, from the retailers' listings); seat distance and eye height are still to be measured there.
2. **PC22's cards: mostly known** (section 6). Still to do: two views for 20 minutes on a quiet PC.
3. **Settings per view:** scale, eye, distance to the glass, water, lamps, its own content.
4. **The window edge** for the reef, kelp and deep sea.
5. **The tank shell:** the inside of a tank whose front glass is the screen (the rule at the top): end walls, back wall, corners, bed, the surface from below, the
   lamps' light. The same size as the TV's picture, 1.65 x 0.93 m; its depth is each view's own.
6. **More data per animal** than the 32-byte record holds: one variable-length tail carries fins, tentacles, strands and bones.
7. **Two early tests that each decide a view:** the anemone, and one kelp frond.
8. Strands (jellyfish, then deep sea), leaves (planted, then kelp), big schools and large animals (big tank).

## 5. What is needed from the owner

- **Sketchfab token: done** (23 Dec 2026, `SKETCHFAB_API_TOKEN` in `.env`; tested on five models). PC22 gets it from the encrypted copy: `docs/PC22_AQUARIUM.md`.
- **Purchases: none by default (owner, 23 Dec 2026).** We make each animal ourselves first, from research references, or start from a free scan. The owner needs
  convincing before any model is bought, so a purchase is proposed only with our own best attempt, at the size it appears on screen, next to the paid model's
  pictures and a real photograph. Prices in the briefs are for reference; no paid model has been opened, only its listing pictures seen.
- **The two screens at finsbury:** plan for 30 frames a second, and hope for more. The unfinished reef in two windows of 2560x1440 ran at 33 to 46 on the RTX 4060 (23 Dec), held back by Unreal's render thread, not by the card.

## 6. Facts that touch every view

- **The biggest shared risk** is a surface that looks alive. No view has shown convincing living skin or coral in Unreal yet.
- **Thin swaying things** (leaves, tentacles, fins) may shimmer when the picture is scaled up. Four views depend on it, and nobody has tested it.
- **Smooth dark gradients can show bands,** because the video link is 8-bit.
- **The P4000** draws the reef's stills and clips well enough to judge (about 4 minutes a still), though Unreal 5.9 warns that its generation is out of support. Whether it can feed a screen live is untested.
- **The code is reef-only today:** one exhibit, one scale (1.6), and water values fixed inside the shaders. The second view pays for undoing that: `docs/AQUARIUM_NEW_SCENE.md`, section 3, has the list.

# Open ocean (`open-ocean`)

Added by the owner, 24 Dec 2026, with a picture: `<workspace>/assets/open-ocean/references/owner-bait-ball.png` (not in the repo).

**In the owner's words.** "A VERY large school of fish in open water -- with water surface clearly visible (and strong surface lighting, caustics, etc.) no seafloor visible really, and then managing a LARGE simulation of group behaviours
poss. with e.g. sharks occasionally sweeping past etc. We'd need to manage compute budget, but it would be quite compelling visually IF it can be made to work." And: "A lot of the wonder is the group behaviour which means we might want quite
'cheap' fish models (so long as they scintillated, caught the light, etc. and turned in sync with naturally emerging waveforms) so we can reserve the compute for the group simulations."

**What the picture shows.**
- Turquoise water, brightest at the top where the sun stands behind a broken surface. No floor.
- One mass of fish, wider than tall, filling two thirds of the picture: lobed, not round, with a fold down the middle of its top and a hollow opening round a shark below.
- Fish are dashes of light. In one patch they all lie the same way and are bright; in the next, turned a little, they are dark. The boundary between the patches is the wave.
- The edge is loose: single fish and wisps. Its far side fades into the water, dark below, bright above.
- One pale shark close under the mass; others as dark shapes at the edges of the picture.

**What the TV is:** a window of the underwater house (outdoor view: the room's eye, one sea seen from both TVs).

**Where the compute goes.** The fish is a dash with a flank that mirrors the water's light by the way it is turned, a dark back and a bend in its tail. Everything else goes to the school.

**Nothing is drawn or staged.** No centre to circle, no shape, no wave function, no choice of moods on a timer. Each fish acts on a few neighbours, on what frightens it, on the light and depth. Milling, folding, streaming, tightening, the hole round a shark
and the running flash have to come out of that. A fish swims along its own nose, turns no faster than a sardine and banks as it turns. It has no `swim.py` body: at 40 microseconds each, ten thousand would take 400 ms.
The sharks are the big tank's, and swim by their own bodies.

**What we already know** (`research_notes/Aquarium views/kelp-and-school.md` part 2; `hall-tunnel-and-bait-ball.md` part C; `research_notes/Aquarium animal motion/schools-and-predators.md`)
- One core, a sixth of the fish deciding each step, laptop: 3,000 fish 0.9 ms, 5,000 2.3 ms, 10,000 8.8 ms at the median, with far worse single steps on a busy machine. That trial had a drawn drum to swim round: not to be used.
- Waves cross a real school at about 7.5 m/s and need fish to copy a neighbour's roll. With each fish acting on the predator alone there is no wave.
- Neighbours 1.2 to 1.3 body lengths apart at ease, 0.7 when frightened. Too much order (0.99) looks like a machine; real mills are untidy from 0.65 up.
- 5,000 fish are 160 kB a step on the wire.

**Not known:** what 5,000, 10,000 and 20,000 instances cost to update and draw on the RTX 4060, with two windows.

## Live since 24 Dec 2026, 22:57 (`aquarium-open-ocean`)

Seen on both Lab screens, from 15 seconds of what Unreal sent to each (23:00): the ball, the sharks, the bright broken surface and the shafts are all there and hold.

Readings, one run on a shared machine, not a controlled test. Two windows on the RTX 4060: 29 to 33 frames a second, graphics time 30.6 to 34.4 ms, the card at 98 % (the lead). Frames came 31 ms apart in the middle, 99 in 100 under 49, worst 55 (mine). The world's step: 4.8 ms, never late.
**Graphics time is the limit.**

For the next version, in this order:

1. **Ragged edges on fast fish.** Worse live than in our films at 60: at 32 frames a second a fish goes twice as far between two pictures, so more of the edge is newly uncovered and drawn at 60 %. Judge it on a film made at 30 frames a second, not 60.
2. **Graphics time.** Base pass 5.9 and velocities 4.9 ms a window (P4000) are the 45,000 drawn fish. The lead's advice: fewer triangles for the far ones, and followers left out where the crowd already hides them, before anything that touches the look. Every reading old and new in turns on the same card.
3. **Steep fish** at the ball's top, and the ball's uneven turning (the world's).

The scene is live, and the service reads the world, the scene file and the record from this repo: a half-done edit to them can go live. Try changes in copies and in `OpenOcean/Trial`, and hand them over whole.

## Two views of one school (the owner, 25 Dec)

"I wonder whether it would be better for the open ocean rather than setting the screens side by side of a large lateral space, instead centering each on the school (initially) but positioning them at 90 degree angles -- so we're seeing the same thing but from different perspectives (i.e. not strictly following the room geometry on this occasion). Since the purpose of this simulation is a bit different."

So this scene leaves the rule that both TVs are windows on one wall. Both look at the same school, their lines of sight crossing at its middle, 90 degrees apart. The windows stay still and the school starts in the middle of both; after that it goes where it goes. Being built: `wip/open-ocean/angles.md`.

**Live since 25 Dec, 00:25** (`around` in the record). The owner: "generally working fine. Occasionally a shark 'materialises' through the plane of the screen. that's the one thing to fix. but I like the fact that they swim quite close past us sometimes - makes it more vivid." So: never through a glass, and the close passes stay.

## Time of day, wind and a storm (owner, 27 Dec)

"Should open ocean have time of day and wind control like coral? should think so." And: "at high winds would be nice to see proper stormy surface etc." On the reef's machinery, nothing copied:
- **Day:** `aquarium/scene/open-ocean-day.yaml` (the record's `day:`), read by `service/daylight.py` as the reef's `day.yaml` is. The open water shows everything through the collection's Sun and Sky, which the plug-in fills from the level's lights, so the level needed no new hook. Noon is the level as built; mornings and evenings low and golden with long shafts; night about 2.3 % of noon's light on the screen (the rows at +0.6 stops: the tone curve's dark toe takes some 8 % before it to 2.3 %, measured in Unreal on 28 Dec, renders/unreal/oo_cal_h0*), as dark as the reef's since 28 Dec, blue, the moon a faint patch in the window (the owner: the reef's night at half the day was "way too much").
- **Night's animals:** `world/open_ocean.py` `_by_night`: only the school's and the sharks' own numbers. The school loosens by night (room 2.1 times, alignment 0.45 times, less pull to the crowd, fewer starts) and is the tight ball again by day; the sharks get hungry 2.5 times sooner round dusk and dawn, 1.3 times at full night.
- **Wind:** the day file's `wind` table (`breeze.py`: a scene's own table; without one, the reef's as before): the same four sea settings and the swell, up to the plug-in's most (14 m/s over 30 km) and six times the scene's swell at 1. The school and the sharks heave with that swell (the world's `water`).
- **Storm:** the level reads the swell's height (Surge0) and from 1.6 to 6 times its own makes a gale (`aq_open_ocean.STORM`, `aq_open_water.Water(storm=...)`, opt-in: every other open-water scene compiles it away): torn grey window, no sun disc, white water in patches, clouds of bubbles under it thinning downwards, specks near the top bright as air, sun and sky dimmed and the sun broken by the white water above. A still's or a clip's storm: `MPC_OpenOcean.Storm`.
- **Pictures:** `aquarium/tools/open_ocean_weather.py` (a queue step) lights and blows a posed level as the service would; `open_ocean_engine.py --night/--swell` poses a night school or records a gale's swell. `tools/open_water.py` draws the same on the processor (`picture(..., storm=, weather=, swell=)`).

**Gold at dawn and dusk (28 Dec, after the lead's "sunset is green"):** the water body keeps the day's blue (the day file's 6.2, 7.0, 17.0, 17.8 rows: water and sky colours near the day's, dimmer). The warmth is a compile switch of the open ocean's own, `aq_open_water.Water(gold={"from": 0.8, "to": 0.35})` (`@OW_GOLDEN@`, `ow.gold`): worked out from the live SunColor's blue-to-red (0 at the level's own sun, so noon is unchanged), it recolours, at the same brightness, what comes in through Snell's window (the sun, its patch, the glints) most towards the sun and less with distance, and the shafts' albedo looking towards the sun within a few metres of the surface (open_water_surface.hlsl, open_water_volume.hlsl). Kelp, penguins, bubbles: no gold, nothing compiled. Stills: renders/unreal/oo_gold5_h1780_b050, _h0620_, _h1200_.

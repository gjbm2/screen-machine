# Public hall, shark tunnel, bait ball: research note, 23 Dec 2026

> **Read this first (checker, 23 Dec).** The owner has since merged all three into the big tank (`docs/AQUARIUM_VIEWS.md` section 1). So "as agreed: a view of its own" below describes the earlier list. Use this note for parts: sharks overhead, a now-and-then bait ball and attack, and a hall if the owner wants one. The sailfish, dolphins, birds and whale belong to open sea, not a public tank.

1. **None of the three is ruled out by the evidence.** Each has one hard test. The owner decides; the recommendations here are only that.
2. **Public hall: worth testing as agreed.** Putting the tank glass 14 m beyond the TV lets a full-grown 8 m whale shark cross whole, at life size, at 65% of the picture's width. With the TV as the tank glass, the same shark fits only from about 14 m off, where the water leaves about 21% of its contrast (checker, computed).
3. **The hall's risk is the people, not the hall.** In every photo they are flat black shapes, so free models will do. Believable behaviour for hours is the hard part.
4. **Keep the hall almost black:** 2 to 8 visitors, a low rail, a strip of blue glow on the floor, faint panel joints. No mirror floor, no reflections in the glass, no lit faces.
5. **Shark tunnel: better than the review thought.** It can't surround anyone. Looking along it does read as a tunnel, even in a crude CPU sketch: steel ribs shrinking away, sharks crossing between them.
6. **Refraction does the "overhead" for us.** Looking along a tunnel through its roof, every line of sight in the water climbs at 42 degrees or more. You always see bellies, even on a flat TV. It must be modelled; Unreal has nothing ready-made.
7. **Bait ball: the photographs change the design.** The best ones show a small ball, about 2 to 3 m, just under the surface, with up to a dozen sailfish round it. By eye that is several hundred to 1,000 or more fish. The attacked schools actually measured were smaller still: 25 to 150 sardines (corrected; see C2). The calm school wants 3,000 to 5,000.
8. **It can last for hours if most of the time is calm.** Filmed marlin hunts averaged 32 minutes and ran from 5 to 89. Plan a few hunts a day and long quiet stretches between.
9. **Hunters in order of confidence:** sailfish, sharks, tuna, dolphins, then a whale passing by. Gannets have no usable diving model. For a lunging whale there is one paid candidate, not proven (C5).
10. **To start, the owner is needed for** a free Sketchfab token, an Epic account for free crowd models, and, only for an open-sea bait ball, one £28.12 ($35.99) sailfish.

**Marks.** **V** = VERIFIED: source, picture, code or API reply opened by me or the evidence file. **R** = REPORTED, second hand. **G** = GUESS, or a design choice of mine. "Computed" is V only as far as its inputs go. Unreal was not run. Engine paths are under `/mnt/c/Program Files/Epic Games/UE_5.9/Engine/`.

**Covered elsewhere:** tank size, water, life size, sharks, manta and circling logic in `open-water.md`; the school, its solver and its light in `kelp-and-school.md`; refraction through flat glass, banding, the record's tail and two-screen cost in `engine-and-tank-optics.md`.

**Eye height matters to all three.** The TV centres are 2.03 and 2.11 m up (V, `deployments/finsbury/lights/space.added.yaml`), and a seated eye is about 1.2 m (G). Drawn honestly, a seated viewer looks 8 to 27 degrees upwards (computed). The hall's floor would never appear, and in my sketch the tunnel shrank to one rib. So all three use a chosen eye, as `engine-and-tank-optics.md` advises for tanks.

---

# A. `public-hall`

## A1 The picture

**Aim for this one:** Churaumi, Japan. A whale shark whole in frame, a school behind it, pale sand, about a dozen people in black along the bottom quarter, a low rail. https://www.flickr.com/photos/75299599@N00/1086966522 (V; BY-NC-SA, reference only).

**Aim for this mood:** Georgia Aquarium. A manta, soft beams and only two people. A faint upright joint shows in the glass. https://www.flickr.com/photos/95913958@N06/9790370346 (V).

Others opened (V): [rail and scattered people](https://www.flickr.com/photos/29699713@N04/3738365382), [a wide hall with ceiling and exit sign](https://www.flickr.com/photos/55247267@N00/353590420), [a dense crowd](https://commons.wikimedia.org/w/index.php?curid=1055395), [deep blue, packed](https://www.flickr.com/photos/42292964@N07/6237793062).

What they share (V):
- People are close to pure black and fill the bottom 20 to 35% of the picture.
- The floor is black, or has a faint blue sheen. No detail.
- Phones are tiny white rectangles. Children sit, or ride on shoulders.
- Panel joints are faint. I saw no strong reflections in the glass.

## A2 Setting and composition

| Item | Value | Mark |
|---|---|---|
| Real tanks | Churaumi 35 x 27 x 10 m; panel 8.2 x 22.5 m, 60 cm thick, 7 joined panels | V tank, R panel |
| | Georgia 82.3 x 36.6 m, 6.1 to 9.1 m deep; window about 18 m wide | V tank, R window |
| Ours | The `open-water.md` tank, with its glass **14 m beyond the TV** | G |
| Scale and eye | Life size. Eye 2.75 m from the TV and 2.45 m above the hall floor, level with the picture's centre. That is a visitor on a raised back row | G |
| Window visible | 10.1 x 5.7 m of glass | computed |
| Floor | Enters 11.7 m in, so 2.3 m of it shows: a strip about 7% of the picture's height | computed |
| Visitors | 1.7 m tall, 1.5 m from the glass: 33% of the height | computed |

**What the distance buys** (computed; animal 5 m behind the glass, flat-glass refraction included)

| Glass beyond TV | Glass visible | 8 m whale shark | 1.7 m person |
|---|---|---|---|
| 10 m | 7.7 x 4.3 m | 80% of width | 45% of height |
| 12 m | 8.9 x 5.0 | 72% | 38% |
| **14 m** | **10.1 x 5.7** | **65%** | **33%** |
| 15 m | 10.7 x 6.0 | 62% | 31% |
| TV as the glass (`open-water.md`) | 1.7 x 0.9 | overfills by 2.0 times (corrected; 1.7 left out refraction) | none |

- It also makes the animals easier. A 3 m manta 8 m behind glass at 12 m is about 920 pixels wide, so skin and fins need roughly half the close-up detail.
- The cost is immediacy. Nothing ever comes up to *your* glass.
- **Light:** all of it from the tank. Black hall, blue falling on the rail and on shoulders. No spotlights.
- **Colour:** water as `open-water.md`. The hall 0 to 2% of white, never pure flat black.

**CPU sketch** (V as run; ellipsoid animals and people): with the glass 12 m in, the composition works at once. The people set the shark's size better than anything else could. Two people read as well as six.

## A3 Cast

| Who | Size | Count | Speed | Habits | Source |
|---|---|---|---|---|---|
| Whale shark | 5.5 to 8 m | 1, away for long spells | 0.61 to 0.82 m/s; faster in the 30 min before feeds | Long laps, gliding | Georgia paper (V) |
| Manta, sharks, trevally, sardines | see `open-water.md` | as there | | Same simulation | |
| Adult visitors | 1.55 to 1.85 m | 0 to 7 | Walk 0.6 to 1.2 m/s | Drift in, stop, watch, sway, film, leave | G |
| Children | 0.9 to 1.4 m | 0 to 3, each with an adult | Quicker | Run up to the glass, sit, point | G; seated and on shoulders in photos (V) |
| Staff member | adult | rare | | Crosses at closing | G |

- I found no published figure for how long people stay at a giant tank. At a small Vancouver exhibit it was 25.9 against 57.1 s ([thesis](https://open.library.ubc.ca/cIRcle/collections/831/items/1.0054771), R).
- Visitors stay longer when an animal is in sight (Rotterdam Oceanium study, R).
- Georgia feeds at 10:30 and 15:00 (V).

## A4 Logic

**Existing:** the tank, circling residents and event clock from `open-water.md`. The animals ignore the hall.

**New: `visitors.py`** (all constants G, to be set against footage)
1. **Arrivals** in random groups of 1 to 4. The mean number present follows the clock: 5 by day, 2 in the evening, 0 at night. Hard cap 8.
2. **Stay:** log-normal, median 3 minutes, mostly 1 to 12.
3. **Places:** 12 standing spots, filled so that the middle third stays clear. No one stands in front of a hero's planned path for more than a few seconds.
4. **Attention:** each person watches one animal. Head first, then chest, 0.3 to 1.2 s late, never two together. A passing whale shark draws most of them.
5. **Actions** (Rocketbox's sitting clips are all on chairs, so sitting on the floor needs a made pose)**:** shift weight every 8 to 25 s; phone up when the hero is within 6 m, held 5 to 20 s; at most two phones lit at once; a parent bends to a child.
6. **Walking:** straight lines with slowing, and 0.6 m kept clear between people.

**Over an hour:** groups come and go, and the hall is sometimes empty. **Over a day:** opening, two feeds with a small crowd, a thinning evening, then an empty hall with the tank alone. **Rare:** a child alone at the glass with the whale shark passing; a school party sitting on the floor for ten minutes.

## A5 Assets, gaps, routes

| Asset | Source, licence, id | Detail | Verdict from picture |
|---|---|---|---|
| **Microsoft Rocketbox** | [GitHub](https://github.com/microsoft/Microsoft-Rocketbox), MIT | 115 rigged people incl. 4 children; 2K textures; about 0.5 MB FBX each; 471 animation files (V, GitHub API) | Dated game people when lit. **Plenty as black shapes.** First choice: no account needed |
| **City Sample Crowds**, Epic | Fab, free, `903037e9-e1ac-4f41-96e8-1683c6fa7ad4` | Unreal format, rigged; face count not checked | Best looking, but buyers rate it 2.9 of 5 (42): no 5.8 update, slow, white dots in DX12. Test before relying on it |
| MetaHuman Crowd Sample | Fab, free, `5f481d73-afb1-4d94-ba6e-7cabf5d296fa` | Unreal format; not checked further | Listing only |
| Renderpeople Scanned 3D People Pack | Fab, free, Unreal only, `2e872a96-686e-4955-8256-82fa19904f92` | 9 scanned people; the listing says rigged and animated ones use the Epic skeleton | Very good. One carries a child |
| Humano man with phone | Fab, free, `e8bf6150-…` | Static | Good, but frozen: only for a passing glance |
| Hall, rail, frame, bench | Ours, by script | Boxes and tubes | No gap |
| Whale shark, manta, sharks | `open-water.md` section 5 | | |

**Gap: actions.** Rocketbox has nine idles, breathing, looking round, crouching, sitting, phone calls and texting, waving and walking (V, file names). I found none for "raise a phone and film", "lean on a rail", "point at the glass" or "lift a child". **Route:** script the arm on top of an idle; a phone at eye level is one pose. Odds good for the phone and pointing, poor for lifting a child (G). Leave that out.

## A6 Engine

| Capability | In 5.9? | What we write | Cost | Cheaper fallback |
|---|---|---|---|---|
| Water starting at a second glass | `VolumetricFogStartDistance` exists (V, `Source/Runtime/Engine/Classes/Components/ExponentialHeightFogComponent.h:176`). `aq.water_path` measures from the TV (V) | One more number: distance to the tank glass. Fog starts at a flat depth plane, parallel to the glass, so the corners match (corrected; `VolumetricFog.cpp:1496`, `HeightFogCommon.ush:568`) | None to speak of | Fog off, painted beams |
| Tank refraction | No | Squash depth behind the glass by 1/1.34 in the vertex shader | None | Leave out; it is 65 against 60% of the width |
| Animated people | Yes. `InstancedSkinnedMeshComponent.h`, `AnimBank.h`, and per-instance manual clip time with blending in `AnimSequenceTransformProviderData.h` (V, `Source/Runtime/Engine/Classes/`) | Scripted import; a clip command | Under 0.5 ms for 8 (G) | 8 ordinary skeletal actors |
| Head and arm on top of a clip | Control Rig, IK Rig plugins present (V) | A small two-bone solve | Small | More clips, no gaze |
| Floor glow | Lumen reflections exist but are off here. Planar reflections leave Lumen out (V, `Source/Runtime/Renderer/Private/Lumen/Lumen.cpp:246`) and redraw the scene | Floor material works out the reflected ray, picks up the water's average colour, blurs it upright, and darkens under each of up to 12 people | Under 0.2 ms (G) | Plain gradient |
| Blue rim on people | Yes | Edge light from the window, about 3% of white | None | |

**What the 32-byte record can't carry:** clip, clip time, blend, gaze, arm. Give people their own message, about 10 a second. It is a new group type, not a change to the fish record.

**Each piece of the hall, answered**

| Piece | How to do it well |
|---|---|
| **Floor** | Black with a soft blue strip by the glass. A sharp mirror looks like a showroom, and none of the photos has one |
| **Glass edge** | Dark frame at the bottom only, plus joints every 3.2 m, 25% darker than the water. The sides run out of the picture |
| **Visitors** | Silhouettes with a faint rim. Few. Never cropped at the ankles by accident |
| **Reflections in the glass** | One or two dim phone glints, no figures. The TV already reflects the real room |
| **Ceiling, exit sign** | Leave out. A green sign would be the brightest coloured thing in view |

## A7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Same idle twice, or two people in step | Random start time and rate +/-8%; no clip twice in 10 min on one person | Log clips for 4 hours |
| Feet sliding | Speed taken from the clip | Side camera clip |
| Everyone facing dead ahead | Gaze rule; some people talk to each other | Watch 10 minutes with the tank hidden |
| Cardboard outline | Rim light, hair, bags, loose clothes | Still beside a photo |
| Water haze lying over the people | Second glass distance | Black level on a chest: under 2% of white |
| "A picture of a window" | Hall kept dark and small; the animals stay the subject | Cover the people: does the picture improve? |

## A8 First spike, and what kills it

**Spike:** three Rocketbox people in black in front of a plain moving blue card, for ten minutes, with gaze and one phone. No tank needed.
**Kill result:** shown on a TV beside ten minutes of real hall footage, a viewer picks out the fake from people's *movement* in under a minute, and a second pass on clips doesn't fix it. Then drop to one or two people who mostly stand still, or an empty hall.
**Second spike:** the tank with 0, 2 and 6 people. If the owner prefers 0, that is the answer.

## A9 Verdict

| As agreed: hall in the picture | As recommended: water fills the screen |
|---|---|
| **Can be seriously good. Odds about 60% (G)**, resting on people | **Safer.** Odds rest on one hero animal seen close |
| The clearest way to see a whole grown whale shark at life size: about 58% contrast at 5 m | A 5.5 m juvenile fits from about 9 m; a grown one from about 14 m, as a faint shape |
| Animals smaller, so easier to make convincing | Animals large, so every flaw shows |
| "I'm in a great aquarium" | "I have a great aquarium" |
| The criticism is fair: it *is* a window inside a window | Direct |

**My recommendation:** treat them as two viewpoints on one tank. Build the water first, then add the hall as a second eye position. Most of the work is shared, and the owner can compare the two directly.

## A10 What is noticed

- **Ten seconds:** the size of the shark against the people. **Ten minutes:** a child runs up, a phone comes out, the crowd turns together. **Tenth week:** the light through the day, the empty hall late at night. The people are what wears thin first.
- **Lit room:** good. Mid-blue and black hold up; the black parts will show the room.
- **Second screen:** the same hall, further along. With the eye blend at 0.5 and the glass 12 m in, the gap is 3.8 m at the glass (computed), so a visitor leaves one TV and appears on the other about 3 to 4 s later. An 8 m whale shark spans both at once: nose on one, tail on the other.

---

# B. `shark-tunnel`

## B1 The picture

**Aim for this one:** the arch low in the frame, a sawfish lying over the top, seen looking up and along. https://www.flickr.com/photos/15609463@N03/15853383777 (V).

Others (V): [down the tunnel, ribs, rock either side](https://www.flickr.com/photos/8073513@N03/6751993873), [whale shark over the tunnel](https://www.flickr.com/photos/44124401641@N01/3567804533), [shape against rippled light](https://www.flickr.com/photos/44124401641@N01/3567817825), [the "smiling" belly](https://www.flickr.com/photos/44124401641@N01/3568634442), [Georgia](https://www.flickr.com/photos/42016359@N00/6502345983).

What they share (V): bright rippling surface overhead, thin dark ribs, streaks of light along the acrylic, white bellies with mouths and gills, a near-black floor.

## B2 Setting and composition

**The tunnel:** inside radius 1.4 m, axis 1.0 m above the floor, acrylic 10 cm, ribs 10 cm wide every 2.4 m, dark benches to 0.75 m, water surface 6 m above the floor (G). Published tunnels are mostly round, some elliptical or square (R, Wikipedia).

**Framings tried in a CPU sketch** (V as run: true refraction at a round tunnel, painted surface light, ellipsoid sharks)

| Framing | Result |
|---|---|
| **1. Along the tunnel, end point near the bottom of the frame.** Eye 1.3 m up, 2.75 m from the TV, picture centre 1.65 m | **Best.** Four or more ribs shrinking away, bellies between them, almost no floor. Reads as a tunnel at once |
| 2. Same, level eye at 1.55 m | Reads fastest, but a third of the picture is floor and bench |
| 3. Honest seated eye, 1.2 m, picture centre 2.07 m | **Fails.** One or two ribs and an expanse of water |
| 4. Wide 58-degree field, end point at the bottom | Good, with more overhead. The alternative if 1 feels narrow |
| 5. Camera tipped up 38 degrees | Biggest bellies, but one rib and no depth. It could be any glass roof |
| 6. Side bay, looking out | Not a tunnel. It is `open-water` |

**So: framing 1.** The TV is the tunnel's mouth. Nothing in the frame claims the room is inside it, so the picture stays honest.

**Sizes:** a 2.4 m shark side-on is 59% of the width 4 m in, 45% at 6 m, 37% at 8 m (computed, unrefracted). It appears and leaves behind the curve of the arch, which gives a natural entrance every time.

### The curved glass

Two results matter (computed: `cyl.py` with acrylic; a second script for the long view without it):

**Across the tunnel, nothing changes.** An eye on the axis meets the curve square on, so size across is true. 0.3 m off the axis it is out by 2 to 5%; 0.9 m off, by up to 20%.

**Along the tunnel, everything does.** A line of sight can't enter water at a flatter angle than about 42 degrees to the glass:

| You look up at | In the water the line climbs at | Reflected by the acrylic |
|---|---|---|
| 8 degrees | 42 degrees | 46% |
| 16.5 (top of framing 1) | 44 | 22% |
| 26 | 48 | 11% |

(Reflection corrected: the first figures, 42, 19 and 8%, were for bare water with no acrylic.)

- **This is why real tunnels feel overhead,** and it survives on a flat TV. Every animal seen through the roof ahead is seen from below.
- The far animals are squeezed end to end: a 2.4 m shark lying along the tunnel, 1 m above the roof and 8 m from the eye, spans 3.1 degrees, not 4.3. Nearby it is slightly stretched.
- The far roof turns into a mirror. That gives the light streaks in the photos.
- Snell's window begins about there, so the top of the frame holds the true bright surface.
- An older article on Kelly Tarlton's says fish look "one third smaller" (R, [Engineering NZ](https://www.engineeringnz.org/documents/2934/informit.121495214808474.pdf)).

**What a flat TV can't do:** surround you, put anything behind your head, or shift as you walk. Nothing cures that.

## B3 Cast

| Animal | Size | Count | Speed | Habits | Source |
|---|---|---|---|---|---|
| **Sand tiger** | 2.25 m mean | 2 to 3 | Slow; one tail beat in 2.72 +/- 0.10 s | Same direction 99.7% of the time; glides only 0.6% | Tate 2013 (V, [link](https://escholarship.org/uc/item/1sp623k5)) |
| Sandbar or bull shark | 1.8 to 2.4 m | 2 to 3 | 0.62 to 0.72 m/s | Steady laps | Weihs 1981 (V) |
| Rays | 1 to 1.5 m across | 3 to 5 | 0.3 to 0.6 m/s (G) | Slide over the roof, belly down | Photos (V) |
| Sawfish or guitarfish | 2 to 4 m | 0 to 1 | Mostly still | **Lies on the acrylic**, gills working | Photos (V); times G |
| Green turtle | 1 m | 0 to 1 | 0.3 to 0.5 m/s (G) | Passes, rises to breathe | G |
| Trevally or snapper | 0.4 to 0.7 m | 20 to 40 | as `open-water.md` | Loose files along the ribs | |

## B4 Logic

**Existing:** `open-water.md`'s circling residents, one headline at a time, 60 s of quiet after.

**New**
1. **Roof lane.** Each resident's lap crosses the tunnel at 0.3 to 1.5 m above the acrylic. Aim for a crossing in the first 8 m every 25 to 60 s (G). Some follow the tunnel for a few metres first.
2. **Keep-out:** a cylinder of radius 1.55 m, plus half the body's depth. Bend the path, never bounce.
3. **Rest.** A ray or sawfish settles on the roof for 10 to 40 minutes (G), with slow gill movement and small shifts. It is a hero that hardly moves, so motion can't betray it.
4. **Under-glow:** bellies lit weakly from the sand and the tunnel, not from above.

**Over an hour:** two or three close passes worth looking up for, one rest. **Over a day:** morning beams, flat noon, evening, then blue night lamps with sharks as shapes. **Rare:** a shark swims the full length towards you, overhead. **People:** none by default. One distant figure now and then could come from the hall's work.

## B5 Assets, gaps, routes

| Asset | Source, licence, id | Detail | Verdict from picture |
|---|---|---|---|
| **Bronze whaler (87)**, Caribbean reef shark (54A) | Digital Life; `open-water.md` | 168k/8K; 21k/4K | Best sharks, but good models rather than photographs: yellow eye, plastic fins. Keep beyond 2 to 3 m. **Undersides not seen: check first** |
| Sand tiger (115) | Digital Life, `dbf13551c99948d09968b898e973e7be` | 221k, no texture | Right shape; must be painted |
| Sand tiger shark, 1231shark | Sketchfab, CC BY, `d2bd700430134b2f9febfc1de0873493` | 49.7k/1K, static, bent | Weak |
| Animated Sand Tiger Pack, John Bolton | Fab, $9.99, `7ad6a110-0165-4df9-8b9a-c2d73ad65f00` | 2 clips | Plain, middling |
| Saw Shark, Viverna | Fab, $29.99, `634d2d69-7a2d-47b8-b636-82bceae48d5b` | Rigged, 13 clips | A sawshark isn't a sawfish |
| Sawfish, 4DMax | Fab, $3.99, `4a5b22d9-5c8a-49a2-8999-8d4016092b50` | Seen; marked AI-made | Weak. Avoid |
| **Green turtle (72B)** | Digital Life, `c90a930f8b2a4cc8bc516742a0df01d9` | 27k/8K, animated; a **juvenile** green turtle | Usable. Flippers need its own clip |
| Tunnel, ribs, benches | Ours, by script | | No gap |

**Gap: bellies.** Most models are made to be seen from the side or above. Here the belly is the picture: mouth, teeth line, five gill slits, nostrils, claspers. **Route:** repaint undersides from belly photos, white to grey, with modelled mouth and gills where the scan lacks them. Odds good for a requiem shark, moderate for a sand tiger's teeth (G).
**Gap: sawfish.** No good free one. A ray at rest does the same job.

## B6 Engine

| Capability | In 5.9? | What we write | Cost | Cheaper fallback |
|---|---|---|---|---|
| **Curved refraction** | No. Unreal's refraction is a screen offset (V, `ERefractionMode`, `Source/Runtime/Engine/Classes/Engine/EngineTypes.h:362`) | Move every animal vertex to where it *appears* from the one eye. On the axis this is a one-number solve per vertex, 4 or 5 steps. Off the axis, a small lookup table | Small (G) | None. Without it the bellies go |
| Shadows with moved vertices | `MaterialExpressionShadowReplace.h` exists (V) | Unmoved positions in shadow passes. Shadows falling *on* animals will still be sampled in the wrong place | | No animal-on-animal shadows |
| Steady upscaling | `MaterialExpressionPreviousFrameSwitch.h` (V) | Apply the same move to the last frame's position | | |
| Vertex-move limit | Ours is 60 cm (V, `engine-and-tank-optics.md`) | Raise to several metres for these species, or they vanish at the edges | Weaker culling | |
| Tank floor, surface, light | `surface.hlsl` is analytic (V) | Bend the ray once at the tunnel, then use it as now | Small | |
| Haze outside the tube only | Volume materials feed the fog grid (V, `Shaders/Private/VolumetricFogVoxelization.usf`) | Density zero inside the cylinder. Real sight lines bend, so shade haze by true water distance and use the grid for beams only | 0.5 to 1 ms (G) | No beams |
| Acrylic streaks | Translucent surface | Fresnel from the table above, two or three lamp streaks, faint scratches | Overdraw, about 0.3 ms (G) | Painted |

**The 32-byte record is enough.** The move belongs to the screen, not the animal. It needs one fixed eye per screen, which we have. A rest pose can use the spare field.

## B7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| Ribs look like hoops drawn on a picture | Animals pass behind them; ribs have thickness and catch blue light | Still beside the aim picture |
| Dark, flat bellies | Light from the sand; real mouth and gills | Belly close-up before any tunnel is built |
| Shark cuts the acrylic | Keep-out radius | Closest distance logged over 4 hours |
| Kinks in a body near the tube | Enough vertices; exact solve | Straight rod test, below |
| Perfectly clean, invisible roof | Streaks, faint scratches, joint lines | Photo comparison |
| Endless tunnel | A bend, or a dim wall, 15 to 20 m in | Look |

## B8 First spike, and what kills it

**Spike 1, CPU only:** redraw framing 1 with a real shark mesh and its belly texture. Stills, no engine. **Kill result:** the owner looks at it on the TV and doesn't feel "under" anything. That ends the view for almost no cost.
**Spike 2, engine:** a 3 m striped rod at five places outside the tube. Compare with the Snell calculation. **Pass** within 4 pixels. **Kill result:** visible bending or shimmer as the rod crosses a rib, that more vertices don't cure.

## B9 Verdict

| As agreed: the tunnel | As recommended: dropped, sharks overhead in the big tank |
|---|---|
| **Possible, and its own picture. Odds about 50% (G)** | **Cheap,** nearly free once the big tank exists |
| Ribs, curve and bellies: nothing else on the list looks like it | Loses the ribs, and most of the bellies: a flat window with a level eye sees sharks from the side |
| Won't surround anyone. A visitor will say "it's a tunnel", not "I'm in a tunnel" | Never raises the question |
| Needs curved refraction and painted undersides | Needs neither |

**My recommendation:** don't drop it yet. The review's reason is true, but the sketch shows the view doesn't depend on surrounding you. Let spike 1 decide, after the big tank's animals exist.

## B10 What is noticed

- **Ten seconds:** the ribs, then a white belly sliding over. **Ten minutes:** the ray lying on the roof, breathing. **Tenth week:** the evening light. The fixed ribs are the strongest and least changing part of any of these views, so it suits an hour, not a day.
- **Lit room:** very good. It is the brightest of the three.
- **Second screen:** two TVs can't both look down one tunnel. Put the side of the same tank on the second, so a shark leaves the roof on one and passes level on the other.

---

# C. `bait-ball`

## C1 The picture

**Aim for this one:** Joe Daniels, Mexico. A small bright ball near the surface, left of centre, about a dozen sailfish at every depth and angle round it, sails up, clean blue, broken light above. https://www.flickr.com/photos/joedaniels/24939442469/ (V; reference only).

| Reference (all V) | What to take | Average colour, sRGB |
|---|---|---|
| The aim picture | Arrangement, calm | [7,90,147]; top [30,112,167], bottom [14,67,113] |
| [Striped marlin, tiny distant ball, fan of beams](https://www.flickr.com/photos/vincentpommeyrol/55682190616/) | Empty space, light converging downwards | [41,99,147] |
| [Marlin striking from below](https://www.flickr.com/photos/vincentpommeyrol/54203875431/) | Flat-topped ball pressed against the surface | [71,108,149] |
| [Sailfish close, sail up, purple](https://www.flickr.com/photos/joedaniels/25011517060/) | Hero skin and sail | [12,90,145] |
| [Large mill of scad seen in deep blue](https://www.flickr.com/photos/toryjk/55436258706/) | The calm phase: hollow, folding, thousands | [3,59,139] |

**These change the brief.** In the hunting photos the ball is small and the hunters are the show. The great turning mass belongs to the calm phase. The owner's line, "thousands turning as one, with hunters cutting through", gets both, one after the other.

## C2 Setting and composition

- **Place:** open sea, water 30 m or deeper so no floor shows. The surface is in the top 10 to 20% of the picture (V, aim picture and both marlin wide shots).
- **Depth:** eye 3 to 4 m down (G). Sailfish hunts were filmed 0 to 5 m deep (V, papers in C3).
- **Scale:** life size, with the reef's wide 58-degree field, since this is a wild scene.
- **Water:** clear ocean, light lost at 0.05 to 0.06 per metre (G). At 12 m that keeps 49% contrast at 0.06, against 27% in tank water at 0.11 (computed).

| Distance in | Picture covers | 2.5 m ball | 2.3 m sailfish | 19 cm sardine |
|---|---|---|---|---|
| 5 m | 7.2 x 4.0 m | 62% of height | 32% of width | 102 px |
| **8 m** | 10.5 x 5.9 | **43%** | 22% | 70 px |
| 12 m | 14.9 x 8.3 | 30% | 15% | 49 px |

(computed, 3840 px wide)

**How many fish** (corrected). The filmed sailfish attacked schools of only **25 to 150 sardines**, split off from thousands ([Herbert-Read 2016](https://arxiv.org/abs/1603.00869), V). The photographs show more. **Aim for 300 to 1,000** (G): cheaper than first planned, and it can visibly shrink. The first estimate used anchovy density, 115 to 366 per m3 (Graves 1977): 480 to 1,530 fish in a 2 m ball, 940 to 2,990 in 2.5 m, 1,630 to 5,170 in 3 m. A 19 cm sardine is a bigger fish than an anchovy, so the true numbers are several times lower. "10 to 20 m across" is also written (V as Wikipedia text), but at 8 m that is a wall of fish, not a ball.

## C3 Cast

**Pick one place at a time.** These hunters don't share one sea, and a mixture would be wrong.

| Hunter | Place | Size, count | What it does | Source |
|---|---|---|---|---|
| **Sailfish** | Off Cancun | 1.8 to 2.5 m, 6 to 12 of groups of 6 to 40 | **One at a time.** A new fish approaches every 6.5 s (median). An attack takes 2.6 s. Comes from behind at about the school's speed, slides the bill in, slashes or taps. 24% catch one; 95% injure some | V: [1](https://pmc.ncbi.nlm.nih.gov/articles/PMC5124094/), [2](https://pmc.ncbi.nlm.nih.gov/articles/PMC5498294/), [3](https://pmc.ncbi.nlm.nih.gov/articles/PMC4043100/) |
| Striped marlin | Pacific Mexico | 2 to 3 m (G), 5 to 10 | Dash from the side every 3.2 +/- 2.7 s; 14% catch | V: [Hansen 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10107233/) |
| Sea lion | Pacific Mexico | 1 to 5, usually 2 | Loops up from 0.5 to 1 m below; 19% catch | V, same |
| Common dolphin | South Africa, NZ | 2 to 2.4 m (G), 6 to 15 | Circles to pack the ball, dives together, in lines or in rings. About 3 changes of tactic a bout | R, [Massey theses](https://mro.massey.ac.nz) |
| Copper shark | South Africa | 2 to 2.8 m (G), 3 to 8 | Slow circling below, then straight through. School opens 1.5 to 2.5 m, closes in about 18 s | R, repo animal notes |
| Yellowfin tuna | Warm oceans | 1 to 1.5 m, 5 to 20 | Fast files past and under. Cruise about 1 body length/s | R (JEB 206:2749) |
| Gannet | South Africa | 0.9 m (G), bursts of 1 to 6 | Drops 0.3 to 9.7 m deep at 2.9 +/- 1.5 m/s with a white trail | R, [Ropert-Coudert 2004](https://polaris.nipr.ac.jp/~penguin/oogataHP/library/BD04-01.htm) |
| Whale | South Africa | 12 m (G), 1 | Passes. A real lunge takes about 5 s: humpback 4.8 +/- 3.0 | R |

**The prey:** sardines, 19 cm (V, sailfish papers). Neighbours 1.2 body lengths apart (V, Graves). Alarm runs through the school faster than any fish swims, and light flashes with it (V, [PMC10361475](https://pmc.ncbi.nlm.nih.gov/articles/PMC10361475/)).

**How long a hunt lasts:** 13 filmed marlin hunts averaged 32 +/- 7 min, range 5 to 89 (V, Hansen 2023). The common line that balls "seldom last longer than 10 minutes" (V as Wikipedia text, and used in `kelp-and-school.md`) doesn't fit them. In the Azores, dolphins and birds built hunts in three stages, mostly at dawn and dusk (R, Clua and Grosvalet 2001; site refused me).

## C4 Logic

**Existing:** event clock, second-order turning, and the compiled school solver tried in `kelp-and-school.md` (0.9 ms at 3,000 fish, 2.3 ms at 5,000). Use that solver, not another. Its tight ball of 1,500 fish is about 2 m across: about as dense as the densest anchovy photographed.

**New: a hunt director** (durations G unless noted)

| Phase | Lasts | What you see |
|---|---|---|
| **Calm** | 40 to 120 min | 3,000 to 5,000 fish, loose and wide, turning slowly. Beams. Small shivers of light with no visible cause |
| **Gathering** | 3 to 8 min | Pale shapes at the edge. The school tightens and rises, and most of it leaves, so 300 to 1,000 stay |
| **Hunt** | 5 to 40 min, mostly 10 to 20; real range above | A tight ball under the surface. One hunter in, the rest circling |
| **Ending** | 5 min | Hunters drop away. Scales sink, glinting. The ball loosens |

- **Two to four hunts a day**, more likely morning and evening, plus one whenever someone asks for it.
- **Attack loop, sailfish:** approach, bill in, slash or tap, turn away. Measured odds: approach to ready 79%, slash touches 71%, tap touches 89% (V). A token enforces one attacker.
- **Slow it down.** The real 6.5 s would mean about 295 attacks in 32 minutes. Hold strikes to one every 15 to 40 s, with bursts at the measured pace for a minute at most. A settable `intensity`.
- **The ball should dwindle** (corrected). Real groups caught 0.66 +/- 0.17 sardines a minute (V, Herbert-Read 2016), about 21 in 32 minutes, not the 70 first worked out here. Against 25 to 150 fish that is a large share, and it gives the hunt a natural end: a smaller, looser ball, then a break for the deep. With 1,000 fish nobody would see the loss, so let some flee.
- **Circling hunters** keep 2 to 5 m off at staggered depths, sails down; a sail goes up only on approach.
- **School under attack:** alarm passed fish to fish, a hollow round the hunter, then closing. Constants from the school note: react at 2.0 to 2.5 m, closed again in 5 to 18 s.
- **The calm school nearly disappears.** Silver sides mirror the water (`kelp-and-school.md`). So the quiet hours depend on beams, surface light and those small shivers, not on the fish count.
- **Calm-phase change:** school size and shape drift by the hour. Some days are all calm.
- **Rare, once a day or less:** dolphins in place of sailfish; a gannet burst; a whale passing 15 to 25 m off, half lost in blue.
- **Taste:** no blood. Falling scales are true to life and beautiful.

## C5 Assets, gaps, routes

| Asset | Source, licence, id | Detail | Verdict from picture |
|---|---|---|---|
| **Sailfish, Nestaeric** | Fab, £28.12 ($35.99), `54762ac4-4e5f-402a-b285-3a80f395316f` | FBX, rigged, 16 clips: swim, speed-up, turns, bite | **Excellent; best found. The lead** |
| Sailfish, Bilalov | Fab, $29.99, `2dcfb8e2-8c18-4779-92fd-b6a115f9efd9` | 17.8k/2K, 52 clips | Fair, dull |
| Free sailfish | Sketchfab: Mehrus `5c7b14e2…`, REDSIDE `78249838…`, Ghosttisti `ea8008ec…` | 4.7k/1K; no texture; 400k/2K | **Poor. No good free one** |
| Striped marlin, Joskata | Fab, $15.99, `97e1788f-c962-4491-928b-0ded0e723ef5` | 4K, sold as low-poly | Good |
| **Common dolphin (101A)** | Digital Life, CC BY-NC, `806e869737644122a57da96340fa167e` | 231k/8K, animated | Excellent |
| Bottlenose (61A) | Digital Life, CC BY-NC, `2ec20f15b08c4c2fb16e4df5d837b893` | 40k/4K, animated | Good, plain |
| **Bronze whaler (87)** | `open-water.md` | 168k/8K | This *is* the copper shark |
| Yellowfin; bluefin | ffishAsia, CC0, `d4eeea976932414d91fc786ce6cec547`; `88d6e843abfb44d086341323e99b83ac` | 1.39M/4K; 1.17M/4K, static | Superb shape, dead-fish skin. Repaint |
| **Humpback, CARIMAM** | BY-NC-SA, `f85fe853de6b4ff4a0bb3cfed2bc14a4` | 41k/4K, static | Very good for a pass |
| Humpback, Nestaeric | Fab, $35.99, `7e2b2127-a089-4ef1-af1a-b7041e6f4cf2` | | Excellent picture, but 4 buyers average 1.5 of 5, with no reasons given |
| Humpback, Etherion | Fab, $24.99, `5cfb9f18-13d8-49ec-8aa7-7db26329d10a` | 8K, spline animation | Picture shows an open mouth. Whether it opens and closes is unproven |
| Bryde's whale | Sketchfab, `9c0c47ec…`; NSMT `35199d70…` | | **No.** One is a mislabelled humpback, the other a stranded carcass |
| Sea lion (86) | Digital Life, `3a0cef26f2ec4e17907bb43e53b5b471` | 150k/8K, static, no rig | Good body from a live animal, plain smooth skin (corrected; agrees with the seal note). Needs a rig |
| Gannet | D'Arcy Thompson museum, CC BY, `012bc06098db4e408001281ed6b187e7` | 600k/4K, static | Mounted bird, standing |
| Sardines | ffishAsia, CC0, `c62e1491ce5144358bacb09b9b539177`, `3ca7caa7f6e14bbb8c5e17381d5d8c39` | | See the school note |

**Part by part, can it be made good?**

| Hunter | Evidence | Odds (G) |
|---|---|---|
| Sailfish | Best model, measured behaviour, side-to-side swimming we already have | Good |
| Sharks | Shared with two other views | Good |
| Tuna | Superb scans; seen small and fast | Good after repainting |
| Dolphins | Good model. Up-and-down tail, 0.5 to 2.9 Hz at 0.7 to 3.4 m/s, about 20% of length (R). Must surface to breathe. Everyone knows how a dolphin moves | Moderate |
| Whale, passing | Good static model, slow beat, far and hazy | Moderate to good |
| **Whale, lunging** | One paid model is pictured with its mouth open; no expanding throat found | **Poor to unproven.** Leave out for now |
| **Gannets** | No diving model. Fold and slim the museum scan by script; seen 8 m off for under 3 s inside bubbles | Moderate at that distance; poor near |
| Sea lion | Good shape, no rig; flexible swimmer | Poor |

## C6 Engine

| Capability | In 5.9? | What we write | Cost | Cheaper fallback |
|---|---|---|---|---|
| Up to 2,500 fish (300 to 1,000 while hunted) | Our instanced path (V). 2,500 records are 80 KB a tick, about 4.8 MB/s at 60 a second (computed) | Lower-detail models for distance. The calm 5,000 double it; see the school note for its cost and test | 1 to 2 ms with shadows (G). Only about 500 instances measured so far | 1,000 fish |
| Flashing as one | Material | Mirror-like flank facing the sun, so a small roll flashes. Roll comes from the solver. The school note found half-resolution drawing lost 37% of the brightest glints: draw this view at 75% | Small | |
| Up-and-down swimming | `fish_move.hlsl` bends sideways only (V) | The same wave turned upright, with the flat fluke lagging | Small | |
| Sail up and down, colour change | No | Two extra values per fish | None | Sail always half up |
| Surface close overhead | `surface.hlsl` (V) has mirror and window | Rougher, brighter, with foam patches. The camera is 3 to 4 m down, so it is far more exposed than on the reef | Small | |
| Splash, bubble trail, scales | Cards like the reef's snow | "Burst at this point" command. Bubbles rise 0.15 to 0.3 m/s; scales sink 1 to 3 cm/s (G) | Under 0.5 ms (G) | Scales only |
| Beams fanning downwards | Volumetric fog in place | Live sun values (`engine-and-tank-optics.md` C3) | As now | |

**What the 32-byte record can't carry:** sail height and colour together (one fits the spare field, two need the proposed tail), a hunter's jaw, and a fish held on a bill. Bursts are commands. Dolphins fit: the species picks the upright wave.

## C7 What gives it away

| Tell | Cure | Check |
|---|---|---|
| A spinning ball of clones | Four sizes and tints; folds, a hollow, stragglers | One frame beside the scad photo |
| Fish part *before* the hunter arrives, all together | Alarm by neighbour and by sight | Frame-by-frame, one strike |
| Hunters queue politely or strike together | Token, plus uneven waits from the measured spread | Compare intervals with the papers |
| Bill passes through fish | Slash as measured: body steady, head turns up to 575 degrees/s (V) | Slow playback |
| Repeating hunts | Place, hunters, length and ending all vary | Log of 30 simulated days |
| Dolphin that never breathes | Surface trip every 1 to 3 min (G) | Log |
| Flat, clean surface | Foam, chop, broken sun | Beside the aim picture |
| **Never a rest** | Calm most of the day | Share of time hunting: under 15% |

## C8 First spike, and what kills it

**Spike 1:** 800 sardines (was 1,500) and one shark standing in for the sailfish, 10 passes, drawn as lit bodies on the CPU from the school solver. **Kill result:** the hole opens like a machine, or the school looks like particles beside real footage, after two rounds of tuning.
**Spike 2, engine:** 1,000 fish hunted by 8, then the calm 3,000 (was 2,500 and 8), 3 m under a rough surface, all features on. **Kill result:** over 3 ms for the ball at 1440p, or flicker in the far fish that upscaling doesn't settle. Then use fewer, larger fish.
**Spike 3:** 20 minutes of calm alone on the TV. **If nobody would leave it on, the view fails**, however good the hunt is.

## C9 Verdict

| As agreed: a view of its own | As recommended: a rare event in the big tank |
|---|---|
| **Can be seriously good. Odds about 60% (G)** with sailfish; less for a full cast | **Easier, but a different thing** |
| Sailfish, dolphins, birds and a whale are possible in principle | None of them. Aquarium sharks are fed, and a tank of about 2,000 herring is the published example (V, `open-water.md`) |
| Rough surface and open ocean: unlike any other view | Same water as every other day |
| Mostly calm, with real drama a few times a day | Drama very rarely |
| The review is right that non-stop hunting would tire | Avoids it |

**My recommendation:** keep it as its own view, built around calm with hunts as events. Start with sailfish and sharks. Add dolphins next, and a passing whale after that. Leave gannets for later and the whale's lunge out until a model exists. It comes after the big tank and the school solver, because it uses both.

## C10 What is noticed

- **Ten seconds:** silver turning under a broken blue ceiling. **Ten minutes:** the shapes at the edge, and that the school has noticed. **Tenth week:** which hunters came today. People will ask for the hunt, so give it a button.
- **Lit room:** good. Bright top, mid-blue, strong glints. Dark below, with few details to lose.
- **Second screen:** the same water, further along. The ball drifts from one TV to the other over minutes; during a hunt the circling fish show on the second.

---

# Shared work and order

| Work | Hall | Tunnel | Ball |
|---|---|---|---|
| Big tank animals and circling (`open-water.md`) | N | N | sharks |
| School solver (`kelp-and-school.md`) | w | - | **N** |
| Own eye, scale and exhibit switch | N | N | N |
| Water starting at a second surface | N | N | - |
| Curved refraction | - | **N** | - |
| Animated people | **N** | - | - |
| Painted undersides | - | **N** | w |
| Upright swimming wave | - | - | N for dolphins |

N = needed, w = would help. **If all three stay:** big tank, then the hall (shares the most), then the bait ball, then the tunnel. The tunnel's CPU still can be tested at any time.

**Working files** (temporary): `/tmp/claude-1000/s/149038344333/scratchpad/htb/own/` holds the size, tunnel-refraction and sketch scripts and `sheet.png`, `sheet2.png`; `/tmp/claude-1000/s/149038344333/scratchpad/hall/cyl.py` is the curved-glass check.

---

# Independent check, 23 Dec 2026

**Confirmed**
- Hall and tunnel geometry, recomputed with separate code: window sizes, whale shark and visitor sizes, floor strip, the 42 degree limit and the climb angles, tunnel shark sizes, ball and fish pixel sizes.
- Rocketbox: MIT, 115 people, 471 animation files, and no clip for pointing, leaning, filming or lifting. The project is archived but downloads.
- Every Sketchfab and Fab item named still exists, with the licence and size stated. Pictures looked at.
- Unreal: refraction is a screen offset only; crowd clips can be timed by hand; planar reflections leave Lumen out; our vertex-move cap is 60 cm.
- Sailfish behaviour (24% catch, 95% injure, 6.5 s between approaches, 2.6 s an attack) and, from the abstract, 13 marlin schools and over 5,000 attacks.

**Corrected**
- The hunted ball was too big against its own source, and its losses too high.
- The acrylic reflects a little more. The fog starts on a flat plane, which is good news.
- A whole whale shark is possible without the hall, only faint.
- The sea lion's shape is good; what it lacks is a rig.

**Unproven**
- That scripted visitors stay believable for hours. No clip was played.
- Curved refraction by moving vertices, with shadows and upscaling. That the tunnel reads as a tunnel on the TV.
- Shark undersides: still nobody has seen one.
- All GPU times and all percentages.
- Hansen's 32 +/- 7 minutes and catch rates, the 575 degrees a second, and the 79/71/89% odds: full papers refused. Tate, Weihs and Graves were not reopened.
- Dolphin, tuna, gannet and whale figures: still second hand.

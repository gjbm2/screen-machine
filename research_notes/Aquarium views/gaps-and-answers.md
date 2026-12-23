# Gaps and answers: a hard look at the aquarium research

Written 23 Dec 2026, 15:40, after reading every note in this folder, the four build notes, `docs/AQUARIUM.md` and `docs/AQUARIUM_VIEWS.md` (15:32 version). The terrarium note did not exist yet. Nothing was run in Unreal.

**VERIFIED** = read in source or config, or computed here. **REPORTED** = a page or another note says so. **GUESS** = my judgement.
"Notes" are named by file. UE = the Unreal 5.9 source on the laptop, `Engine/Source/Runtime/Renderer/Private/` unless a longer path is given.

## Ten lines

1. **Most notes were written before the owner's rule that a tank must look like a container.** Five of them hide the walls, lamp and waterline on purpose. Section 1 gives frames that work.
2. **At life size a container only shows if the tank is smaller than the TV, or stands behind it.** A 1.56 x 0.72 m tank at the glass fills 72% of the picture and shows both ends and the lamp.
3. **The refraction trick breaks once air and water share the picture.** The answer is to squash the water's depth by 1/1.36 and leave the eye alone. Never do both.
4. **Lumen's bounce light is too coarse for a tank at default settings:** its cells are 20 cm. One setting fixes that. Nobody needs to enlarge the world five times.
5. **Every view asks for a sharper picture than the time budget allows.** At 67% resolution, two screens need about 23 ms. Finsbury is a 30 fps job; the laptop shows one screen.
6. **One addition to the animal record carries every special animal.** Five notes describe it five ways.
7. **Owner-listed animals (seal, octopus, shrimp, seahorse, turtle, snake) need bones,** which `engine-and-tank-optics.md` ruled out. That decision has to be reversed.
8. **The list is sound.** Keep every view. Don't drop cichlids: they are the best first tank. Don't make home-reef second.
9. **Still without a full brief:** terrarium, the merged home-reef, the merged big tank, and moon jellies in a visible tank.
10. **Two cheap tests come before everything:** one TV session with test clips, and two views timed on PC22.

---

## 1. The visible tank

**The clash.** `docs/AQUARIUM_VIEWS.md` now says walls, corners, lamps, surface and glass edge must show. Against it:

| Note | What it says |
|---|---|
| `freshwater.md` | 2.1 m tank, no side walls in frame |
| `home-reef-and-night.md` | Crop below the waterline, lamps unseen |
| `jellies.md` | 3.2 m tank, a borderless blue panel |
| `cichlid-goldfish-cylinder.md` | 2.1 x 1.0 m tank, wider than the 1.66 x 0.93 m TV |
| `engine-and-tank-optics.md` | Shows a surface band; lamps never seen |

**Frames that obey the rule** (VERIFIED, computed: eye 2.75 m back, level with the middle, 1.66 x 0.93 m TV, water depth squashed by 1.36):

| Tank face (depth) | Stands behind the screen by | Tank fills | Each end wall | Animals drawn at |
|---|---|---|---|---|
| **1.56 x 0.72 m (0.55)** | 0 | **72% of the picture** | 6% of the width | **life size** |
| 1.50 x 0.60 m (0.55) | 0 | 58% | 5.8% | life size |
| 1.20 x 0.60 m (0.50) | 0 | 46% | 4.3% | life size |
| 1.80 x 0.80 m (0.60) | 0.6 m | 63% | 5.2% | 82% |
| 2.10 x 1.00 m (0.65) | 1.0 m | 73% | 5.2% | 73% |

- **Start with the first row** (GUESS on taste). It leaves about 18 cm above the tank for the lamp and a lit wall, and 5 cm at each side.
- **Light the wall behind the tank.** Black margins would look like a badly cropped video (GUESS).
- **An off-centre eye shows more of one end.** With the eye 0.4 m to one side: 9.1% and 2.9%. Past about 0.8 m the near wall is hidden (VERIFIED, computed). So each tank should have its own nearly central eye, not the room's shared one.
- The tank notes' animal sizes in pixels still hold for the first three rows. Their layouts, shoal sizes and camera crops must be redone.
- **Cichlids and goldfish** suit this frame easily. **Home-reef** loses about a quarter of its reef wall.

**Outdoor views.** `deep-sea.md` section 8 has the best answer: one full-screen step that draws a rounded dark edge and a thin line of light at the glass. Use it for all three: 5 cm corners and an 8 mm edge for reef and kelp, 18 cm and 18 mm for the deep sea. No other note mentions the portal. It involves no refraction problem, because it lies on the glass.

## 2. Refraction: one method

Three notes use two constants and three methods: 1.33 (`freshwater.md`, `home-reef-and-night.md`), 1.36 (`engine-and-tank-optics.md`, `cichlid-goldfish-cylinder.md`), and a 1/1.34 squash (`hall-tunnel-and-bait-ball.md`).

- **Moving the eye back by k and squashing the depth by 1/k are the same thing** when the glass is at the screen: 0.0000 px apart (VERIFIED, computed). Applying both would double the effect.
- **Use 1.36.** Worst error against true refraction is 2.0 px at 4K, against 6.7 px for 1.33. It stays best with the tank set 0.1 to 0.95 m back (VERIFIED, computed over a 0.6 m deep tank).
- **Moving the eye fails when air is in the picture.** Air behind the glass plane drawn with the moved eye lands up to 58 px wrong at 0.5 m deep (VERIFIED, computed). That covers rim, lamp, wall behind, waterline and a tank set back from the screen.
- **So, for any tank with air in view:** keep the real eye and squash water depth in one shared vertex step, this frame and last frame alike. The simpler option is to keep the moved eye and stretch the still, simple air parts by 1.36. Good for cichlids; wrong for the terrarium, where animals live in the air.
- **Don't also model the tank shallower,** as `home-reef-and-night.md` suggests ("0.6 m as 0.45 m").
- Open sea views keep the eye as it is.
- **Terrarium, extra:** its pool is seen from above. That needs a see-through surface with reflection, which no note covers.

**Sides and surface mirrors.** `engine-and-tank-optics.md` uses mirrored copies and a screen-space surface; `freshwater.md` uses a second camera. Use the engine note's: the second camera draws the scene twice. Unanswered: the corner, where the surface reflects a side wall that is itself a reflection.

## 3. Bounce light at tank size (settled on paper)

VERIFIED in UE source:
- The far-field cells: `r.LumenScene.GlobalSDF.Resolution` 252 over `ClipmapExtent` 2500 cm (`Lumen/LumenScene.cpp`) = **19.8 cm a cell**. A 0.6 m deep tank is three cells deep.
- The finer per-object route is off in our project: `r.Lumen.TraceMeshSDFs=0` in `DefaultEngine.ini`.
- **Three** size limits drop small things: `r.LumenScene.SurfaceCache.MeshCardsMinSize` 10 cm, `r.AOGlobalDistanceField.MinMeshSDFRadius` 20 cm, and `...MinMeshSDFRadiusInVoxels` 0.5, about 10 cm here. No note lists the third.
- `r.Lumen.DiffuseIndirect.SurfaceBias` is 5 cm: too much for a pebble.
- An object's own distance field has 5 cm cells by default (`r.DistanceFields.DefaultVoxelDensity` 0.2). Raise the resolution scale on tank rocks and wood.

**Tank settings to try first (GUESS until seen):** `ClipmapExtent 500` (4 cm cells reaching 5 m, enough because the cells centre on the eye), `MeshCardsMinSize 2`, `MinMeshSDFRadius 4`, `SurfaceBias 1`. If still flat, turn on `TraceMeshSDFs`.

- `freshwater.md`'s "lower two settings" isn't enough. `engine-and-tank-optics.md`'s "leave the bounce on" is right but untested at this size.
- **The x5 enlarged world is not needed.** It does the same as `ClipmapExtent 500`, and it disturbs fog, shadows and the link. Drop it.

## 4. Time, frame rate and the two cards

- `jellies.md` and `freshwater.md` want 67% internal resolution; `kelp-and-school.md` 67 to 75%. **The budgets assume 50%.**

| Internal resolution | One view | Two views |
|---|---|---|
| 50% | 9.1 ms | 15.8 ms |
| 60% | 11.0 | 19.7 |
| **67%** | **12.6** | **22.8** |
| 75% | 14.6 | 26.8 |

(VERIFIED as arithmetic; the base times are a GUESS from the engine note, which itself warns that a finished scene costs more.)

- 60 fps allows 16.7 ms, 30 fps allows 33 ms. **Plan finsbury at 30 fps and 67%.** Both its screens already receive 30 fps video (`hevc-2160p30`, `deployments/finsbury/publish-destinations.json`, VERIFIED).
- **Video encoding points the same way.** From `frame-export.md`'s figures: all on one encoder at 60 fps is about 110%; at 30 fps about 55% (computed from REPORTED numbers).
- **The engine note adds all encoding and memory to the 4060.** In fact stream_service renders and encodes north on GPU 1 and south on GPU 0 (VERIFIED, same file). Unreal's own link encode stays on the card that draws.
- **The P4000 is not ruled out as a renderer.** UE warns that Pascal is out of support but still starts (VERIFIED, `Engine/Config/BaseHardware.ini`). Nanite needs DirectX 12, Shader Model 6 and 64-bit atomics (VERIFIED, `WindowsD3D12Device.cpp`); Epic's [sample page](https://dev.epicgames.com/documentation/unreal-engine/valley-of-the-ancient-sample-game-for-unreal-engine?lang=en-US) says Maxwell or later will do, and Pascal is later (REPORTED). Without Shader Model 6, Lumen and Nanite switch off silently. **Test:** start the engine on it once and read the log. If it passes, each card could draw its own screen, with two engines following one world. Its speed is unknown.
- **Thin things need width.** One internal pixel at 50% is 1.30 mm at the glass, at 67% 0.97 mm (VERIFIED, computed at 2560 across). Rule for all views: at least 3 internal pixels for leaves and tentacles, 1 for a lone thread on plain ground (GUESS).

## 5. One record tail for every special animal

The 32-byte record lacks shape. The notes offer: a strands message (`jellies.md`, `freshwater.md`, `deep-sea.md`), a new message type (`home-reef-and-night.md`), a bones message (`night-macro-deep-and-seal.md`), a record tail (`engine-and-tank-optics.md`), a clip message for people (`hall-tunnel-and-bait-ball.md`).

**These are one thing.** Each species group already sends its record size as a 16-bit number; both ends merely refuse anything but 32 (VERIFIED, `protocol.py` `unpack_state`, `SMStateLink.cpp`). Allow "32 + a species-defined tail", up to 65,535 bytes. The link is TCP with a 16 MB limit, so size is no obstacle (VERIFIED).

| Tail | Size per animal (from the notes) |
|---|---|
| Angler: jaw, rod, lure, fins | 32 B |
| Goldfish fin strips | 768 B |
| Jelly strands | about 2.1 KB |
| Squid arms / fanfin / long siphonophore | 1.7 / 4.3 / 1.8 KB |
| Anemone, sent as one animal | about 18 KB |
| Bones: 8 bytes each | seahorse 160 B, shrimp 480 B |

- Up to 16 numbers: per-instance data. More: a small texture. Bones: Unreal's poseable component.
- Send this tick and last tick, or motion blur and the upscaler smear.
- **The two spare bytes** cover small cases: discus colour and fin spread, cichlid bars, flashlight-fish light. Let each species define them.
- **One short event list** (place, colour, time, spread speed) serves sparks, flashes, splashes and the bait-ball strike. `deep-sea.md` and the night notes each invent one.

**Bones come back.** `engine-and-tank-optics.md` says nothing needs a skeleton. The owner's list has a seal, octopus, shrimps, seahorses, turtles and snakes. First proof: the free sea slug from `night-macro-deep-and-seal.md`. An octopus and a snake may do better as strands (GUESS).

## 6. Lamps: work no note owns whole

- `Sun` and `Sky` are already live values in the shaders; the "first job" in several notes is partly done (VERIFIED, `SMParams.cpp`). Water colour, haze, surface height and waves are still baked, and `docs/AQUARIUM.md` says they stay fixed per map. The contract wins over the engine note's wish to make more live.
- **There is no control for lamps at all** (`deep-sea.md` section 7). Needed by home-reef, jellies (changing colour), planted, cichlids, goldfish, terrarium and deep sea. Build once: up to four lamps with place, aim, colour, brightness and cone.
- **The engine doesn't dim lamplight through water** (REPORTED, `deep-sea.md`, from `VolumetricFog.usf`). It matters at 5 m, hardly at 0.5 m. Do it for the deep sea only.
- Coral glow is a fixed value, so it would shine at night. Scale it with the light.
- **Poster check:** a dark frame can fail it (`deep-sea.md`). The same goes for the reef at night. Take posters with lamps up, or at day.

## 7. Contradictions in single views

| View | Clash | Settle it like this |
|---|---|---|
| home-reef | Owner wants seahorses with an anemone and tangs | Seahorse keepers advise against anemones; tangs are disputed; mandarins are fine in a big mature tank (REPORTED, [seahorse.com](https://seahorse.com/topic/compatibility-list/), [Bulk Reef Supply](https://www.bulkreefsupply.com/content/post/md-2018-06-secrets-for-success-rules-you-should-follow-to-keep-your-seahorse-aquarium-thriving), read as search extracts). **"A tank per screen" solves it:** layout A has the anemone, clownfish, tangs and shrimps; layout B is a quiet tank with seahorses, a mandarin and sea fans |
| home-reef | Seahorse, mandarin and shrimp exist only in the macro brief at 3x size | Redo at life size: seahorse about 230 px at the glass at 2560 wide, shrimp and mandarin 85 to 100 (computed). Seahorses need close perches |
| home-reef | Anemone odds: 40 to 50% in one note, 65 to 70% in another, same generator, different species | Both GUESS. One test, with the bubble-tip anemone, since a comparison film exists |
| jellies | `jellies.md`'s heroes are orange sea nettles; the owner's list says moon jellies with changing lamps | Owner wins. Moon jellies are clear, so the see-through layering test moves to the front. Lamp colour suits them; it would spoil amber nettles |
| jellies | Review: flat tank as wide as the screen. Owner: visible container | A flat front 1.5 m wide with rounded, visible ends. Smaller bells (12 to 16 cm), 8 to 10 animals (GUESS). The cylinder note's glass work helps |
| big-tank | Hall note frames a room and a window; `open-water.md` makes the TV the glass | Decide the distance first. A window 8 x 4.5 m seen from 11 m behind the TV fills 93% of the frame but draws animals at 20% size (VERIFIED, computed). **Recommend:** the TV near the glass, one acrylic joint and a strip of floor in view, no people (GUESS) |
| big-tank | Bait ball brief has sailfish and dolphins | Neither fits a public tank. Use trevally attacking a school of 2,000 to 5,000. Skip the sailfish purchase |
| kelp | Review drops the seal; the owner wants one now and then; the seal note says feasible | Do it as a passing shape at 4 m or more, after the bones route works |
| cichlid | Review says drop; its own note shows both reasons were wrong | Keep, and move up |
| goldfish | "Common goldfish" scan and £16.99 ranchu recommended | `freshwater.md`'s check: the first is a wild carp, the second AI-made. Use neither. Fab's Goldfish_Variety 1 (£23.43) or a Sketchfab model |
| planted | Fins as 4 shape numbers, or as strips | Both are record tails: numbers for discus, strips for goldfish |
| planted | Nanite leaves considered; engine note says no | No |
| reef | `animals.md` has Caribbean species; the contract and art direction Indo-Pacific | Contract wins |
| reef | `art-direction.md` says the surface is never in frame; the contract shows it | Contract wins |
| deep-sea | Older notes test near-black video; the new brief is blue and murky | `deep-sea.md` replaces them. Still test lamps-down levels (codes 8 to 20) and picture brightness pumping when a bright animal passes |
| deep-sea | World scale: deep-sea 1.0 (perhaps 0.75), reef 1.6 | Fine, once scale is per view |
| all | `world-feed.md` passes fewer per-animal shader values than the contract's 12, and uses two local players | Contract wins |
| all | Eye heights differ by view: below centre, above, tilted | Tanks: the middle of the pane. Sea views: as their notes say. Needs a per-view eye setting |

**Money and accounts**
- Several notes call an Epic account a blocker. Unreal is already installed under the owner's account (`aquarium/README.md`). Free Fab items are not blocked.
- A Sketchfab token is the one real blocker. None was found in `~/.config/screen-machine` (names listed, contents not read). It gates the big tank's best models, some goldfish and free deep-sea models.
- `deep-sea.md` asks for £142.16 at once. **Don't buy the set first.** Its first test needs one anglerfish (£39.06, or the free pack's).

## 8. Assumptions many views share and nobody tested

1. **The upscaler copes with thin swaying things.** Every plant, tentacle, fin and strand rests on it. If not, planted, kelp, jellies and home-reef all change.
2. **Two finished views fit one card.** The evidence is one 20 s laptop run of a test scene.
3. **The TV shows dark blue without bands or pulsing.** Decides jellies, night reef and deep sea.
4. **Downloaded models are as good as their thumbnails.** None was opened, and no rig was checked.
5. **Life-size fish read well** on a TV two metres up, seen from across a room.
6. **Surfaces can look alive.** The latest reef render has good water, light and fish, but coral and rock are still plain white (seen, 15:30; work in progress). No view has shown a convincing living skin yet. This is the biggest open risk to "seriously good".
7. **Every success percentage in these notes is a GUESS.** Don't rank by them.
8. **Changing view hides an engine restart** of up to a minute behind a still. Acceptable only if a view stays up for an evening.
9. **The screen's size.** The room file records 2.0 m; the notes assume a 75 inch, 1.66 m panel (REPORTED, `engine-and-tank-optics.md`). The shared eye blend also shortens the eye distance to 2.40 m there. Life size depends on both. Measure the panel once.

## 9. Briefs that would leave a builder stuck

| Brief | Missing |
|---|---|
| Terrarium | Everything, until its note lands: pool from above, reptile motion, air and water in one picture |
| Home-reef, merged | Two layouts, the visible tank, seahorse and mandarin at life size |
| Big tank, merged | Glass distance, which decides animal sizes; one programme joining rays, sharks overhead and the bait-ball attack |
| Jellies | Moon jelly look under changing lamps; the tank's shape and ends |
| Planted, goldfish, cichlid | Rim, lamp, wall behind, corner reflections; behaviour rates for goldfish and cichlids are mostly GUESS |
| Kelp | The portal edge, and who repaints the garibaldi and leopard shark |
| Deep sea | Good brief. Missing: how its three lamps reach the fish shader, and a time budget |

## 10. The list, attacked again

**Nothing should be dropped.** The weakest cases, and why they stay:
- **Cichlid** looks plain on paper. It has opaque fish, bare rock and bright light, so nothing untested stands in its way except the tank itself. That is why it should be the first tank.
- **Goldfish** earns its place through charm and visitors, but only with good fins. After the tail exists.
- **Terrarium** needs the most new work for one view. Last, and it is a "perhaps".
- **Kelp** hangs on one frond test. If fronds shimmer, drop it.

**Not separate views:** sand flat (make it a corner of the reef), public hall, tunnel and bait ball (big tank), discus (a planted layout).

| # | View | Why here |
|---|---|---|
| 1 | Reef, with dusk and night | Under way. Its coral surface is the quality test for everything |
| 2 | Cichlid | Proves the visible tank with the least new art |
| 3 | Jellies | The most striking picture for the least scenery. Needs the tail and a TV test |
| 4 | Planted: discus and roots first, then green with tetras | Big fish and wood before thousands of thin leaves |
| 5 | Big tank | The grandest. Needs the token and shark work |
| 6 | Deep sea | Moved up: its brief is now one of the best, needs no scenery, and reuses jelly strands and lamps |
| 7 | Home-reef | Highest ceiling of the tanks, blocked by the anemone. Test that early; if it passes, move this to 4 |
| 8 | Goldfish | Reuses the tank and tails |
| 9 | Kelp | After the frond test; the seal later |
| 10 | Terrarium | After bones and the split between air and water |

This changes the owner's order (reef, home-reef, jellies, planted, big tank) in two places: cichlid goes in second and home-reef waits for its anemone. **The owner decides.**

## 11. Shared work, in order

1. **TV session:** jelly blue, moonlit blue, lamps-down navy, amber on dark, blinking dots, and life-size stills. Measure the TV's width at the same time.
2. **PC22 session:** two views at 67% and 30 fps for 20 minutes; then one start on the P4000 to read its log.
3. **Per-view settings:** scale, eye, glass distance, water, lamps and content folder. Finish glow following the light.
4. **Portal edge:** one screen step, used at once by the reef.
5. **Tank shell:** glass, rim, lamp, lit wall, waterline, end mirrors, depth squash, bounce settings. Cichlid proves it.
6. **Record tail, spare bytes and event list.** Prove with a waving rod, then the sea slug's bones.
7. **Two early spikes on their own:** the anemone, and one kelp frond. Each result decides a view.
8. **Strands drawn as tubes:** jellies, then siphonophore and squid.
9. **Leaf and sway material:** planted, then kelp.
10. **Big-school code and large-animal paths:** big tank.
11. **Dark-video fixes:** only if the TV session asks.

## 12. Still open

- Does the P4000 start with Shader Model 6, and how fast is it?
- Does the upscaler hold thin moving things together at 67%?
- Do the bounce-light settings in section 3 look right, and what do they cost?
- How far behind the TV is the big tank's glass?
- Can the anemone be generated well enough?
- Which screens get which tank, and will the owner accept cichlids second?
- Terrarium: read its note when it lands and check it against sections 1, 2 and 5.

# Goldfish tank (`goldfish`): what we are making

> **CORRECTED BY THE OWNER, 24 Dec, 09:25: the screen IS the front glass of the tank.** "We shouldn't show a PICTURE OF A TANK, the face of the screen should BE the front face of the tank." The front pane is the TV's whole picture, 1.65 x 0.93 m, edge to edge. No rim, hood, lamp in view, stand, shelf, room wall or drawn glass edge. **And it is seen by somebody standing in front of the screen, not from the room's centre (09:35):** `panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, so both end walls show alike. The container shows from inside: both end walls, back corners, bed, the surface from below. (This note's layout sections were rewritten for it on 24 Dec, 10:20.)

Run 1 of the aquarium day, 24 Dec 2026, 03:20 to 04:35. One builder, offline. **Since then (Run 2, 24 Dec): it moves, it has its real shapes and it has its world.** What was built, how to run it and what is still
wrong: `wip/goldfish/motion.md`, `shapes.md`, `world.md`. Nothing has been in Unreal.
Pictures and films are in the workspace, not in git: `<workspace>/assets/goldfish/references/` and the owner's card `<workspace>/review/goldfish-1-film/`.

## The owner's brief, in their words

- The list (`docs/AQUARIUM_VIEWS.md`, section 1): "Fancy goldfish, gravel, a few plants, perhaps a sunken castle".
- Tanks (23 Dec): "Indoor tanks look like real tanks. You can see it is a container: walls and corners, the lamps, the water's surface, the edge of the glass.
  The TV should read as a window into a real space, not a screen."
- Screens (23 Dec): a tank per screen. "No two screens ever show the same layout"; two variations on one theme are fine.
- Every scene (23 Dec): "Animals are animals. ... we don't want to stage things. The point is to configure and parametise a system and have the interactions emerge."
- The first test (section 3): one ryukin browsing, turning and stopping, beside film of a real one. Start with short-tailed breeds.

## The one thing that matters

One short-tailed ryukin browsing gravel: it hangs nose-down over a patch, works its mouth, turns on the spot with a wobble, goes a little way and stops again.

## The film

**"ソイル水槽に金魚導入！ 〜１匹目はショートテール琉金〜"** (a short-tail ryukin goes into a new gravel tank), channel きんぎょのくぅ, 1080p, 7:37.
https://www.youtube.com/watch?v=9TdfY9ys5a0 . Fetched at 720p: `references/film/ryukin_on_gravel_9TdfY9ys5a0.mp4`.

The fish is in the tank only from 4:29. Before that a man sets the tank up. Use 4:48 to 6:18 (close) and 6:20 to 7:25 (the whole tank, fish small).

**The telling seconds**, laid out as twelve frames in `references/film_sheet.jpg`:

| Seconds | What happens |
|---|---|
| 5:01.5 to 5:02.3 | From tail-on it turns a quarter circle on the spot and tips nose-down |
| 5:02.3 to 5:12.9 | It browses one patch for ten seconds, side-on, almost without moving along |
| 5:13.0 to 5:14.6 | It lifts, turns away in half a second, and waddles off tail-on: about 1.5 body lengths in one second, then it slows |
| 5:45.7 to 5:51 | Facing the glass, low over the gravel, mouth opening and closing |

**Why this one.** Twenty-one films were found and sixteen looked at as frames. This is the only one found with one short-tailed ryukin, close, on gravel, in a bare-glass tank. It is a hand-held hobby film with captions, not a polished one.
**Second reference, for the whole tank:** Solid Gold Aquatics, "Relaxing Goldfish Tank | 10 Minutes of Goldfish", https://www.youtube.com/watch?v=7qRpcTUwYHM
(`references/film/whole_tank_7qRpcTUwYHM.mp4`). A bare-glass tank seen whole, plants, six fancy goldfish, fixed camera. Its fish are too small in frame to copy movement from.
**Also good:** "Dragon Ryukin Aquarium Tank" 4K 60 fps (youtube `e7iO3RlZMlc`): crisp ryukins and the waterline seen from below, but a bare floor. "Luca Foraging" (youtube `Fu8fAapH_4o`): a fantail pecking among pebbles, close.

## What I saw (from the frames, at 2 and at 10 a second, whole and in crops)

**What the TV is.** The front glass of the tank itself, at life size, edge to edge, seen by somebody standing 1.5 m in front of it.

**What must be seen in the first ten seconds.**
1. A fat red-and-white fish, as tall as it is long, hanging nose-down a centimetre or two above pale gravel, its shadow directly under it.
2. It stays on one patch for five to ten seconds, lips pushed out at the grains, side fins paddling.
3. It turns on the spot in under a second, the short double tail swinging round like a fan, and waddles a body length or two to the next patch.
4. Sooner or later a face at the glass: two eyes, a white chin, a mouth opening about twice a second.
5. That it is a tank: both end walls running back from the picture's edges, the back corners, the gravel lying against the glass, the shivering underside of the surface along the top.

**What moves, and how.**
- The body does not bend. From the side it keeps its egg shape through every frame. Only the tail stalk swings.
- The side (pectoral) fins never stop. Side-on, one shows as a pale paddle under the gill, in a different place in every frame at 10 a second. Face-on they stick out like oars and scull one after the other.
- The tail is a short double fan held high. It opens and shuts between frames while the fish holds still. In a turn it swings wide first and the body follows.
- The mouth leads the browsing. Side-on the lips push out as a short tube towards the grains. Face-on the mouth opens to a round O about every 0.4 s.
- The top fin stands like a sail the whole time. The paired belly fins splay under it like feet.
- Travelling, seen from behind, the body rocks from side to side with each tail flick.
- The shadow on the gravel sits right under the fish and shows how close to the floor it is.
- What does not move: the gravel (no grain was seen to shift at this size), the water (no current), the fish's place during a browse.
- The fish's mirror image appears in the tank's end glass when it is near it (5:16).

**Not seen.** A grain being spat out. Chewing with the body level after a peck. The film is too small for grains; look in the 720p frames around 5:02 to 5:12, or in "Luca Foraging". Until one is seen on film, do not animate spitting from the notes alone.

**What kind of thing the hero is.** A stiff, buoyant egg that is rowed and steered by its fins. It is closer to a little airship with oars and a fan than to a fish that swims by bending.
It moves in short pushes and long stops, it turns about its own middle, and it rocks because it is round and top-heavy with a hump.
The wrong model is the reef's: a body wave that glides. The reef's swimming (`animals.py`, `kicks.py`, `body.py`) will make a submarine of it.

## What each animal does all day

Numbers marked F are measured from this film; N are from `research_notes/Aquarium views/cichlid-goldfish-cylinder.md` part B (mostly marked there as guesses). No published time budget for fancy goldfish was found.
One caution on F: this is a new fish in an empty tank with a person at the glass.

**Ryukin, short tail (the hero).**
- Browses the gravel most of the time. F: about 36 of 55 seconds (65 %) nose-down at the gravel. N: 45 %.
- A browse lasts 5 to 11 s on one patch (F: 10.5, 6, 9 s), nose down 20 to 35 degrees, 1 to 3 cm above the grains, drifting less than a body length.
- Between patches it goes 1 to 3 body lengths at about 1.3 body lengths a second (F), then stops. N: cruising 3 to 6 cm/s when it is going somewhere.
- A quarter turn takes 0.5 to 0.9 s, on the spot (F, three turns).
- The mouth works about 2.5 times a second while it faces us (F).
- It keeps to the bottom third (F, the whole film).
- It comes to the front glass and faces out. F: three times in 50 s, with a person there. Give the kind a small pull towards its own front glass and let that be a number. It does not know about the TV or the room.
- It reacts to: food on the surface (N: twice a day everyone rushes up, then twenty minutes of searching), another fish on its patch (N: shoulders, one gives way), a person at the glass (F).
- From the notes, not seen: hanging still with small fin strokes (N 15 %), following another in a loose line (N 5 %), going through an arch (N: about twice an hour).

**Red-cap oranda (the right tank's first fish; no film read yet).** N: slow and stately, keeps to the middle. The same kind of body and the same habits, slower. Fins of medium length.

**Pearlscale (later; no film read yet).** N: a golf ball with a tail, wobbles more, tips nose-down, paddles hard to go nowhere. Short fins.

**Black moor, tosakin, veiltail.** Long trailing fins: only after a long fin has been proved on the jellies' sheets (`research_notes/Aquarium views/freshwater.md`, "Goldfish: can a trailing fin lag and drape?").

**The world, when it is written (not in this run).** One file of habits per kind: the urge to browse, to move on, to look out, to rest, to follow, each with its own clock and weight; who gives way. Four to six fish in each tank.
The arch, the pot and the meetings follow from where the fish wander. Count what each TV saw; if it is too quiet, change the numbers or add a fish.

## Photographs

All openly licensed, from Wikimedia Commons. `references/photos_hero.jpg`: a ryukin from the side (both ways), from behind, from behind and to the side, head-on, from above and below.
`references/photos_set.jpg`: gravel close up, a goldfish nose-down at gravel, an ornament in a tank, a bare-glass tank with its waterline, a home tank as a container, an air stone, ribbon grass, a broad-leaved plant.
Sources (title, author, licence, link): `references/SOURCES.md` and `sources.json`.

**Gaps.** No open photograph of a castle ornament was found (Commons' search was refusing requests; categories were used instead). No photograph straight from the front of a ryukin: use the film's frames at 5:48.
Photographs straight from behind are of a fantail, which has the same double tail.

## The layout, grey

`aquarium/tools/goldfish_sketch.py` draws both tanks as grey solids through both TVs and prints the shares. The windows are `aquarium/service/panes.py`'s. Water is drawn by stretching each ray's depth by 1.36 inside the water
(the same as squashing the water by 1/1.36 and leaving the eye alone). The layout's numbers and the eye are in `aquarium/scene/goldfish.json`, read by the sketch, the world, the meshes and the films alike.

**The tank (both screens the same shell):** the front glass is the TV's picture, 1.65 x 0.93 m; 0.60 m front to back. The bed meets the glass along the bottom, 7 to 7.5 cm deep there.
Both end walls show alike, each about 11 % of the picture's width; the surface from below is a band along the top.

**Left TV (`south-screen`): the castle tank.** Gravel 7.5 cm deep at the front, 23 cm at the back. The castle a third of the way along, turned 24 degrees and leaning 5, foot buried:
49 cm wide, 43 cm high, its arch 17 cm wide and high (a ryukin is about 7 cm wide and 14 cm tall with its fins). Three clumps of ribbon grass behind it. Stones, a broad-leaved plant on the largest.
The air stone's column in the right back corner. Open gravel along the whole front and at the right, for browsing.

**Right TV (`north-screen`): the stone tank.** Gravel 7 to 21 cm. No castle. A group of big smooth stones two thirds along with two broad-leaved plants, a tall stand of ribbon grass at the right end,
a clay pot on its side (19 cm across and 17 long: a ryukin with its fins must fit), low stones. No air stone.

**Measured shares of each picture** (640 pixels across each window, 24 Dec, 09:50):

| | Gravel | Open water | Surface | Set | End walls |
|---|---|---|---|---|---|
| Left TV | 23.3 % | 32.5 % | 11.5 % | 15.7 % | 17.0 % |
| Right TV | 21.8 % | 36.5 % | 11.6 % | 12.8 % | 17.3 % |

A life-size ryukin (11.5 cm of body, 17 cm with its tail) is about a tenth of the picture's width: near 400 pixels on a 4K screen.
Pictures: `<workspace>/assets/goldfish/motion/rounds/layout.jpg`. (`references/layout_grey*.jpg` are the old, small tank.)

**What the grey sketch does not show.** Mirrors in the end glass and under the surface, the lamps' real falloff, pits in the gravel, anything curved in the grass. Its water haze is a sketch's.

## What this view needs from the shared work

**The tank shell** (`aquarium/handover/tank-shell.md`):
- The front glass is the TV's picture; 0.60 m deep; both end walls and the back seen from inside. No rim, hood, lamp or stand.
- The end glass as a mirror of the inside. The film shows the fish's reflection there.
- The underside of the surface as a shivering mirror along the top of the picture.
- A lamp that casts the fish's shadow straight down onto the gravel. The shadow is what says "a centimetre above the floor"; without it the browsing will not read.
- A painted mid blue-grey back.
- Two enclosures in one world, each behind its own TV, each seen through its own window. Scale 1.0, the standing eye in front of each.
- Water depth squashed by 1/1.36 in one shared step, this frame and the last.
- An air stone's column of bubbles: one tank only.

**For each goldfish, beyond the record (position, attitude, stroke phase, strength):** the exact fields are in `wip/goldfish/world.md`. The mouth; the side fins (the platform's rowing); the tail's
swing, trail and opening; the belly fins' lean; and 23 numbers for the cloth of the tail fans and the top fin (the keeper, 24 Dec: on this fish the fins are half the animal). No bones: the body does not bend.
Long-tailed breeds later: the same springy points, more of them, or simulated strips on the jellies' sheets (SHAPE).

**Other instances.** Spat grains, if a spit is ever seen on film: a "grain" kind of about twenty instances, record only. Ribbon grass and leaves: bent in the shader from two numbers a plant, as the planted tank's. Gravel: real grains in the front 25 cm, a texture behind.

**Not needed.** The reef's sea, sun, breeze, schools, ways through rock. The reef's swimming model is the wrong kind for this animal.

## The owner's open choices, and which I took

| Choice | Took | The other, kept cheap |
|---|---|---|
| The film to match | The short-tail ryukin on gravel | Solid Gold Aquatics' whole tank: kept as the second reference |
| Tank size | The TV's own 1.65 x 0.93 m (the owner's), 0.60 m deep (ours) | another depth: `--depth` |
| Left tank's ornament | A sunken castle ("perhaps a sunken castle") | None, or a bridge: one entry in the layout |
| Right tank | Stones, plants, a clay pot on its side, no castle (the note: "two castles kill the joke") | Without the pot: one entry |
| Gravel | Pale buff, rounded, 3 to 5 mm, banked to the back | The film's brown soil granules: a material |
| First fish's colour | Red and white, as the film | Orange and white, as photograph 1: a skin |
| Looking out at the glass | A small pull towards the tank's own front glass, as a number of the kind | None |
| How many fish | One for the first test; four to six a tank later (the note) | |

## Next: in the engine

Run 5 (25 Dec) made the view ready for Unreal offline (the scene script `aquarium/unreal/Python/aq_goldfish.py`, the ryukin's movement
`aquarium/unreal/Shaders/goldfish_move.hlsl`, both tanks from the shared shell, the meshes and maps in `<workspace>/assets/goldfish/`, the record
`wip/goldfish/goldfish.yaml`: `wip/goldfish/mend.md`, `together.md`). **Its engine stage (`wip/goldfish/engine.md`) queued the whole first round and saw none of
it:** the build session was importing home-reef's meshes at Idle priority from 11:25 into the night, 10 to 40 minutes a mesh, and took no other job.

**Queued** (all through the lead's queue, every call clean in a dry run with compile; ids and what each makes in engine.md, "Jobs"): three brings (fish and maps;
the castle tank's set; the stone tank's set), the four looks (`bring(['_v'])`: their paints, the meshes copied in the project), materials, both empty TVs
(`goldfish_r1_empty_south`, `_north`), the hero close and moment a (`goldfish_r1_hero`, `goldfish_r1_a_north`), and `live`. Taken back before they ran (a clip
at that pace was the likeliest to overrun): the EXR and cost clip, and the motion clip; queue them once the pace is known, with `M="scene_still --module aq_goldfish"`:
`$PY add goldfish --minutes 5 --who "Aquarium scenes" "$M --name goldfish_r1_exr_south --size 1280x720 --steps level,still --call \"level=level('south-screen','none')\" --call \"still=still_exr({out}, {w}, {h})\"" "$M --name goldfish_r1_cost_south --size 2560x1440 --cost --steps level,still --call \"level=level('south-screen','a')\" --call \"still=still({out}, {w}, {h}, frames=120, cost=True)\" --rest \"level('south-screen','none')\""`
`$PY add goldfish --minutes 5 --who "Aquarium scenes" "$M --name goldfish_r1_motion --size 1280x720 --steps level,still --call \"level=film('south-close')\" --call \"still=clip({out}, {w}, {h}, frames=120)\" --rest \"level('south-screen','none')\""`
Pictures land in `<workspace>/renders/unreal/<name>/`. With `PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"`: `$PY list`, `$PY wait <id>`.

**When they have run, first:**
1. `aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_rounds sheet OUT.jpg goldfish_r1_empty_south goldfish_r1_empty_north goldfish_r1_hero goldfish_r1_a_north --film 5:03.0,5:48.0,w1:00 --live reef,bigtank_l --cols 3`
   and `... goldfish_rounds measure <the same>` (look_contrast --check, five bands top to bottom). Judge: light from above in pools, the back falling dark,
   the gravel no paler or brighter than the film's, both end walls alike, the surface from below along the top; the fins a smooth clear veil (offline they were
   dots); the red fish's white cheek and throat; the calico at the TV's size. Then beside the live scenes: wet, glossy, translucent, depth, haze, no felt.
2. HDR headroom: `aquarium/tools/builder_cpu.sh python -m aquarium.tools.look_tone_sweep sweep <workspace>/renders/unreal/goldfish_r1_exr_south goldfish --bias 0 --hdr`.
3. The motion: `goldfish_r1_motion` frame by frame (tearing, popping, ghosts behind a turning fish); `goldfish_rounds choppy` has the tape's own numbers.
   The fast fish's yaw buzz (4.9 Hz, rms 5 degrees while it travels) is the thing to look for.
4. The GPU time per window: `goldfish_r1_cost_south/cost.csv` (P4000, 2560 x 1440 at 60 %).
5. A light change is `LIGHT` and `LAMPS` in `aquarium/tools/goldfish_engine.py`, then `goldfish_engine record`; the exposure is the tanks' own, 0
   (`aq_goldfish.EXPOSURE`; `level_at(screen, animals, exposure)` lays another beside it). Never a Film* value.
6. The card clip, once the stills stand beside the live scenes: `scene_still --module aq_goldfish --name goldfish_clip --size 1920x1080 --steps level,still
   --call "level=film('south-close')" --call "still=clip({out}, {w}, {h}, frames=720)" --rest "level('south-screen','none')"` (the tape from 260.5 s: three
   fish in that window for all twelve seconds), then H.264 at `<workspace>/review/goldfish-4-engine/clip.mp4`.

A spit of grains is still not animated: none has been seen on film.

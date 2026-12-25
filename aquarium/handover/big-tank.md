# The big tank: the job's note

Owner, 23 Dec 2026: "an ocean tank in a large aquarium which has manta rays, sharks, turtles etc. large charismatic megafauna, in a maintained tank in a zoo/aquarium".
Session: "AQUARIUM_NEW_SCENE ocean megafauna tank". Research: `research_notes/Aquarium views/` (`open-water.md`, `kelp-and-school.md` part 2, `hall-tunnel-and-bait-ball.md`).

## State, 25 Dec 20:30 (overrides older lines where they differ)

World code since the last note, all committed; the service runs the tree's world code, so each goes live at the next big tank start:
ledges under a banked manta (7ecc0b006), schools close up round a big animal (efd5cf09f, trevally `rejoin` live), turtle clear of the glass in
the corners (45cefe6e3), mantas turn smoothly (ed16a4a39: worst turning acceleration 5981 -> 183 deg/s2; a loop is told to the others whole),
ties of rank by cast order, not address (41db5d9e0). The sharks' turning, measured 25 Dec on seeds 81-83 for 3 min: at most 12-56 deg/s2.
**Cost:** test_its_cost[big-tank] 3.75 ms at the middle on a quiet PC (25 Dec 20:15). The red runs that day (6-16 ms) were the PC's load: A/B of
four commits showed no change between them.
**Held back:** the manta smoothing helper's third patch (each wall scored by itself, `_weigh`): it made a turtle never finish an event.
**Known, not fixed:** the schools' test fails on HEAD (a trevally or fusilier alone ~10-14%, limit 10); a manta can meet another's limp tail
(the look-ahead does not count it as body); the blacktip's published `steering` can say the opposite of what it does (bigtank_shark_swim.py ~212);
the turtle can take two minutes to get down to rest (the look-ahead's sand margin).

**LIVE since 24 Dec 20:26** (af86a56ff, slot Live_b), checked on both Lab screens: the deeper, murkier tank with moving rays, fusiliers, sharks that find
their own way, trevally on their own bodies. Clip on the review page (`bigtank-live-2`).
**Before any publish:** `BIGTANK_SCENE=<the prepared scene file> pytest aquarium/service/tests/test_bigtank.py`, all of it. (The 19:14 publish had only
been tested on the old scene file, and had to be taken back.) Then several other seeds with `wip/big-tank/parked/glass.py`.
**Next publish:** sand tiger's mouth, turtle and trevally look, newer rocks (their boxes go into the prepared scene file, never into the live one before
the copy), the grouper once its fins hold, mantas on their own wings once 20 seeds are clean. Known and small: one shark's side went 3.7 cm past the glass
for a moment, 12 m off to the side (seed 10 at 54 s).

## State, 24 Dec 17:00 (what the lines above do not override still holds)

**The owner's rulings today.** No animal follows a path: no laps, rings or rounds, all of it emerges. They look ahead and steer; nobody is ever
pushed or slides. Big animals need not always be in view ("patience, curiosity and discovery -- within reason"): report the window share, don't
tune for it. Deeper, away from the viewer, so that animals fade into the gloom, with a slider for it. Murkier. Rays that move. Two mantas never in
step. The sand tiger's swimming is approved ("yep. this looks right"): don't change its movement or its width from above.

**How a publish goes:** `wip/big-tank/publish/` (README there). The reef's lead
copies it, after telling us; we then take our waiting Unreal jobs back, check that the folder belongs to the project (`rocks` in big-tank.json is
the project's `<assets>/big-tank/rocks.json`), and answer "copy now" with the commit. It waited for the PC's graphics driver (froze on 24 Dec).

**In the project:** the light, round three (rays, murk, a set 33 m deep); rocks from scans; turtle round six; sharks round five; trevally from
traced plates; fusiliers. **Queued as Unreal jobs, each ending on `live`:** sharks' shape (teeth, traced fins), grouper, turtle round seven (belly,
shell), rocks 2 (when live its 15 boxes, `rocks_built.json`, replace `rocks.json`: then the scene file's `rocks` too), trevally's face.

**The world** (all committed):
- `aquarium/tools/bigtank_ahead.py`: every large animal's look-ahead: others, glass, walls, sand, surface, rocks (`tank.rocks`, boxes). The
  schools have the same inside bigtank_school.py. `World.set_size` / `setting("tank_size")`: 15 to 30 m deep, live.
- On their own bodies (`tank.propel`): sharks live; trevally with this publish. A step: 4.4 ms at the middle, 8.1 at p99, 11.6 at most, of 16.7
  (the least of five identical runs; a single run on the busy PC reads two to four times that at p99).

**Not switched on yet:**
- Mantas (`bigtank_manta_swim.py`, `wip/manta-swim/RESUME.md`): they look right on film. Open: five fresh seeds, getting off the glass if stopped
  nose-on, the sweep along the windows, fewer rounds of the room.
- Turtle (`bigtank_turtle_swim.py`, big-tank-turtle.md section 9, `wip/big-tank/turtle-twist.patch`): right in what it wants, but it paddled on
  the spot when slow. Being reworked: level, neutral, gliding between fewer strokes. Two turtle tests in test_swim.py fail until then.
- Grouper (`wip/grouper/row.json`): hangs 81 to 86 % of the time. Its row goes in after its engine stills are seen and its mesh published.
- Sardine: made, not in the scene (`wip/sardine/`: about 70 fit the time a step has, 200 do not).
- A tighter trevally school; fusiliers' newer colours.

**Then:** the sharks' motor on the traced tails without changing how it looks; encounters and window share again once mantas and turtle roam
(`bigtank_encounters.py`); a new drop-down picture; the shared solids (`service/world/solids.py`) instead of our own boxes.
Temporary files of the day: `~/.cache/sm-bigtank-scratch` (copied 14:50).

## The picture (owner, 23 Dec, evening)

"we have a (fake) glass window into a large tank -- as if there were a room full of water immediately behind the wall, so the sharks or mantas or whatver should be 1:1 sized when they're
close to the 'screen'." And of mantas: "they sometimes sweep quite close to vertical glass (and these ones should)"; "your manta model will need to have the underside of the animal rendered
properly. it's a weird creature close up -- you'll need to research referecne images."

- **The TV is the glass.** Life size, no hall, no frame. The tank's floor is the room's floor, 1.2 m below the picture. The eye is the room's own point, Room centre, 2.5 m back.
- The windows come from the room geometry, which was wrong and is now right: 1.65 x 0.93 m (both TVs are QE75LS03FW), bottom edge at 1.2 m.
- The owner's photo of a hall (`<workspace>/assets/big-tank/references/owner-hall-window.png`, not in git) is for mood only: "don't lean too literally" on it.
- Close passes are the point, so skin must hold at about 2,300 pixels a metre (3840 across the TV).

## Decided

- Scale 1.0, `eye_back` and `eye_drop` in the scene's own record; the jellyfish session builds the switch (`docs/AQUARIUM_NEW_SCENE.md`, section 3).
- One tank behind both TVs.
- Our own water in our own materials. No bones to begin with: the manta's wing and the turtle's flippers are closed forms that a vertex shader can repeat.
- Left wing, right wing and held angle travel in the record's new `k` (reef lead, 23 Dec): 3 x i8, read as -1..1, only for what changes slowly; the beat goes in `phase` and `amp`. After the bending bodies' build.
- The wing needs its own movement limit in its material: a tip moves about 0.66 m each way.

## Written (the world is live code; the pictures so far are processor only)

| File | What |
|---|---|
| `aquarium/tools/bigtank_manta.py`, `_manta_skin.py` | the manta: shape and stroke; colour and relief maps of belly and back, reef and oceanic kinds, drawn from the photographs named in the file |
| `aquarium/tools/bigtank_behave.py` | the mantas' behaviour: laps, the sweep along the glass, the climb up it and over backwards. Nothing passes through the glass (checked in simulation) |
| `aquarium/tools/bigtank_tank.py` | the tank, and the windows and eye from the room's record |
| `aquarium/tools/bigtank_film.py` | `tank OUT.mp4 south-screen from to`, `belly OUT.png reef`. A `.png` gives one still |
| `aquarium/service/world/bigtank.py`, `aquarium/scene/big-tank.json` | the scene's world and cast, to the scene switch's interface (`docs/AQUARIUM_NEW_SCENE.md`, section 3): `World`, `Cast`, `EVENTS`. A species row names its `controller` class and how often it goes to the glass (`act`); one animal is at the glass at a time. Tests: `aquarium/service/tests/test_bigtank.py` |
| `aquarium/tools/bigtank_cpu.sh` | runs a job on the builders' cores, one at a time (the reef's lead, 23 Dec: the PC was overloaded). A frame costs about 2 s of processor; a changed source recompiles once |

**What the wire record carries of a manta** (`Manta.record()`; the material must read the same): `phase` the stroke, in turns; `amp` its strength, 255 = 1.3 of a full
stroke; `bend` how much more the left wing beats than the right, 127 = 0.3; `pamp` 0 beating, 255 gliding with the wings held up; `pect` the tail's sideways curve
(0.5 straight; 0.25 and 0.75 = 0.9 rad a metre). The tail's upward curve waits for the record's `k`. `q` is the body's attitude without the stroke's nod, and `p`
includes its heave. The roster's scale is metres to one unit of the mesh (a manta's mesh is one body length long, 1.89 across).

The wing's lag along the span (`LAG` = 0.25 of a beat) is by eye. The paper's model gives 0.355 for the wing's height, and an angle that produces that ripples like a sheet.

## State, 23 Dec late evening (after the window reload)

**The world has the whole cast** (`aquarium/service/world/bigtank.py`, `aquarium/scene/big-tank.json`): two mantas, a sand tiger, two blacktips, a green turtle.
- **Nothing is staged** (owner, 23 Dec; `docs/AQUARIUM_NEW_SCENE.md`, top). There is no programme and no turns. Each animal has its own habits (which way round
  it goes, where its rounds lie, how wide, at what height: `wander` in the scene file lets them drift) and its own urges on its own clock (`act`: a manta's sweep,
  banked turn or climb at the glass; a shark's pass; the turtle's visit, breath and rest). When an urge comes it looks whether its way is clear and goes; several
  may be at the glass at once. Where along the glass is anywhere: no animal knows where the TVs are. If the TVs are empty too long, the answer is more life in
  the tank (owner, 24 Dec: "it's what zoos do. They don't get to control the animals"): raise a `count` or add a species. A first version had a programme
  that sent one at a time, moved the others back and made all circulate one way: the owner rejected it ("a story about creatures taking turns").
- What a TV would have seen is measured, not arranged: `aquarium/tools/bigtank_cpu.sh --sim python -m aquarium.tools.bigtank_encounters [minutes] [seed] [--touch]`.
  First run (6 minutes, seed 1): something in the picture 96-97% of the time, something close 20-28%, two or more 77-81%, longest empty 4-8 s. Tune the scene
  file's numbers against it, never the outcome. **The owner has not yet said what rates he wants.**
- Keeping clear is local: (1) the lower in `rank` takes a level above or below any higher one within reach, and never crosses its level once alongside
  (`_give_way`; mantas and the turtle also steer aside, sharks have their own sideways dodge; round one that is committed to a manoeuvre they only turn away
  from the glass); (2) one committed to a manoeuvre cannot give way, so the rest keep clear of it, and of two committed ones about to meet the lower breaks
  off (`break_off`); (3) the last resort, four times a second: true skin distance between near pairs, and the lower is eased away under 35 cm (`_apart`).
- Nothing goes into the sand or out of the water (`_move`); the glass is each animal's own business (`step`).
- A step of the whole cast costs about 3 ms on a quiet core (the turtle checks its outline every fourth step).
- Events: `bigtank.EVENTS`. Tests: `aquarium/service/tests/test_bigtank.py` (true outlines against glass, sand and each other; every event asked once; about 2 minutes).

**State, 24 Dec 01:00.** The helpers are all back and their work is committed; their notes stand: `big-tank-unreal.md`, `big-tank-sharks.md`,
`big-tank-turtle.md`. All of it is this session's now.
- **Films of the whole cast:** `bigtank_film world` draws the scene's own world through a TV (five kinds, about 0.9 s a frame). A film of the fullest stretch:
  scratch `film/best.py` (it steps and films in one process: saved worlds break when the classes change).
- **The manta's tail** is towed: one arc from its root, fitted to the way the root came (`Manta._towed`), sent in the record's `k`, drawn alike by the films
  (`bigtank_manta.tail`) and the Unreal shader (0.4 mm apart). The glass check therefore tests the tail Unreal draws.
- **The record, per animal:** manta phase, amp, bend (uneven wings), pamp (gliding), k = tail curve right, up. Sharks phase, amp, bend. Turtle: the table
  in `big-tank-turtle.md` (its head and rudder need `k`, which the reef's plug-in round brings).
- **In Unreal so far:** the manta, the sand, rock, water, surface and lamps, one still (belly at the glass, life size). Since then the manta's shape, skin, tail
  and material inputs changed and were exported again (24 Dec 00:55): the copy in Unreal is old until `bring` and `materials --only manta` run. Sharks and
  turtle are exported, never imported.

Processor: through `aquarium/tools/bigtank_cpu.sh` always, cores 14-19: one render at a time, and one single-thread simulation beside it (`--sim`)
(the live reef lost frames when a job of mine ran unpinned, 23 Dec).

**To go live (24 Dec 01:35): what is done and what is left.**
- Done: the big tank is in `config.EXHIBITS` (`ec4bffb71`: its world, cast, events, scale 1, the eye from the room's geometry: 2.5 m back, 6.5 cm below the TVs' middle;
  no day file, so the service sends it no light). Its species name the imported meshes; the roster's scale is each mesh's unit (manta 1 m of span, sharks 1 m long,
  turtle 1 m of shell). In Unreal the meshes wear their own materials, the level `/Game/Aquarium/BigTank` is saved with the set only, the oceanic manta is `_v1`
  (`bigtank_still --steps live`; `big-tank-unreal.md`, "Ready to run live").
- Left, in order: (1) done 01:50: the sharks are in again with their mended skin and the level is saved live; (2) the reef's lead published it into the spare slot
  (01:53) and restarts the service when the Lab's screens leave the reef: **do not save into `aquarium/service/world/bigtank.py` before that without telling the
  lead** (the restart runs the working tree; it equals `3a336b902` now);
  (3) then, and not before, the renderer's side: add `"big-tank"` to the `exhibit` enum in `stream_service/plugins/sources/aquarium.py` and this preset to
  `aquarium.presets.yaml` (both go live the moment they are saved, and the preset shows on the Room page in Aquarium mode):

      aquarium-big-tank:
        label: Aquarium, big tank
        source: aquarium
        params: {exhibit: big-tank}
        settings: {}
        tags: {auto: false, modes: [aquarium]}

  (4) try it on a Lab screen at a time the lead says is clear: all screens change scene together (one engine), and the reef comes back when nobody asks for the tank.
  It has no poster yet: open water shows while the engine loads. Never run with `-game` so far: expect first faults there (the plug-in's light, the world's cost
  in the runner's child, about 3 ms a step).

**Live, 24 Dec 02:30.** The big tank has run in the engine and on both Lab screens, and it is one of the Aquarium mode's choices on the Room page
(`aquarium-big-tank` in `stream_service/plugins/sources/aquarium.presets.yaml`, `modes: [aquarium]`; the mode's panel offers the choice because two scenes
now carry the word). Measured:
- First run, two direct viewers at 4K (02:21): the reef's engine closed in 5 s, first picture after 35 s and 48 s; 45 frames a second to each view, the card
  14.4 ms a frame, the render thread 22 ms, the world's step 3.4 ms at the middle and 21 ms at worst, none late; no engine faults; card 0 held 7.0 GB; the
  reef came back by itself when the viewers left.
- Lab pair for 150 s through room_service (`for_s`, 02:27): live after 30 s, 44 to 50 frames a second for 75 s, then 21 to 23 for the last 25 s (4,830 frames
  each over 122 s, none dropped). The reef ran at 23 to 36 straight after on a machine at load 11 with card 0 at 90 to 98%, so the slow end is not yet
  pinned on the tank: measure again on a quiet machine before changing anything.
- By eye from the first run: the water is bright teal where the film was deep blue; the back wall reads close and flat; the mantas' backs show pale
  reflective patches. The wing-rim teeth depend on the size the service draws at. No poster: open water shows while the engine loads.

**Keeping clear, where it stands (24 Dec 01:55).** Three 10-minute traces on `3a336b902` (scratch `breach.py`): the glass holds (nothing nearer than 10 cm);
every pair stays 23 cm apart or more except the two mantas going round near each other, whose wing tips came within 2 cm once and 9 cm once. Cause seen in
the trace: the lower one had chosen to pass over, and the last resort (`_apart`) eased it straight away from the nearest point, which was down and sideways,
so the two cancelled. Making `_apart` push the way already chosen (over or under) FAILED the test: it drove an animal into the sand, because the push is
applied after `_move`'s floor and surface limits. The fix to try next: apply the push inside those limits, then the chosen-side rule.

**After that:** the set (a rock shelf in view for the turtle's rest, a back wall and sand that are not bare), then stocking if the windows are empty too long.

**Seen in the films, not yet acted on** (all follow from a true window: sill 1.2 m above the tank's floor, eye 2.5 m back, so the sand shows only beyond 7.4 m):
- The turtle's resting place (`rest` in the scene file, 2.6 to 7 m back) is under the sill: its rest is never seen. A zoo would give it a ledge in view; that is set work (a raised rock shelf), not steering.
- The sand tiger laps low and on its near side shows only fins along the bottom edge; a blacktip pushed up skims the top edge. True to the window.
- The turtle breathing at the surface is above the picture.
- The set is bare: flat sand with a hard far edge and a plain back wall.

## Motion by the body only, and the new look (24 Dec, 02:30 to 04:30)

The owner, 24 Dec: the animals' movement was not plausible ("sharks do not 'translate': they ONLY propel from body movements / sail effects and
currents"), ideally for every animal; and the tank looked flat ("photorealism is more about the rendering and shading than the objects").

**Motion.** `aquarium/service/world/swim.py` is the new core (its header says how it works; sources and measured figures in
`big-tank-propulsion.md`). An animal is a frame carrying a shape that changes by itself; the water's answer to that shape is where the animal
goes. Nothing sets a position or a speed.
- Sharks: `aquarium/tools/bigtank_shark_swim.py`. `SwimShark` keeps the old behaviour's decisions (`think`: a heading and a height) and turns them
  into three wants (turn, speed, climb) for its `Motor`; `Water` steps all the sharks as one set of bodies and writes back where each now is.
  Glass, sand and surface are springy walls on the body's pieces. The world's last-resort shove is a wish (`nudge`), not a move.
- The switch: `"propel"` in the scene file's `tank`: kinds by name with commas (`"shark"`, `"shark,manta"`) or `"body"` for every kind that
  can; `bigtank.World(..., propel=)` is the same for the checks, and `bigtank_film world ... body=shark` films it. **The sharks are on it in
  the live tank since 24 Dec 06:15** (`"propel": "shark"`, 09cd336e8): the world reads the working tree's scene file at each change to the big
  tank. Take the line out and the old motion is back. Measured before the switch, ten minutes on seed 1, old motion against new: something in
  the picture 93% against 95 to 97%, an animal close 15 to 16% against 14%, longest empty 6 to 9 s against 5 to 12 s.
- What came out, nothing forced: sand tiger at its measured 0.37 Hz swims 0.654 m/s (book 0.65), stride 0.77 lengths (0.79), tail swing 0.184
  lengths peak to peak (0.18 to 0.20), Strouhal 0.24, the nose swinging about half the tail. Blacktip 0.89 to 0.91 m/s (0.85), stride 0.74 to
  0.76 (0.72). Asked for a 10 degree climb: on it in 1 to 2 s, no overshoot. Asked 12 deg/s: turns 11.6 to 12.0.
- What it took: the tail's thrust comes from the whole height its wake leaves from (a swept tail fin's tips are far apart though no slice of it
  is tall): `span` in `Spine`. The drawn swing was too wide: `SWING` 0.85 and 0.92 of `bigtank_shark.AMP`, sent in the record's `amp`, so no
  re-export. Pitch is not steady by itself in a shark (no level tail): the tail fin's lean on each stroke holds it (`Motor`), judged by a quick
  sense of the vertical (a quarter of a second; a whole beat was too slow and the loop swung). The paired fins are fixed wings that hold roll.
  A heavy shark (blacktip, 2.5% of its weight in water) rides 2.7 degrees nose up and never swims slower than half its cruise.
- Mantas: `aquarium/tools/bigtank_manta_swim.py` (wings as lifting plates on the same core; the drawn stroke swims as drawn). Not in the world
  yet: `aquarium/handover/wip/manta-swim/RESUME.md`. It cannot yet bank steeply.
- Turtle: `aquarium/tools/bigtank_turtle_swim.py`, in progress.
- Cost: the core's step, the spine's shape and the motor's senses and reflexes are compiled loops (numba, cached beside `swim.py`; the first
  run after an edit to it waits about 7 s). One body: step 38 us (the numpy it replaced: 1.7 ms), shape 22 us (1.2 ms), motor about 30 us.
  The whole world with the three sharks on it: 2.4 ms a step, what the old motion cost; through the live runner's own loop, 60 a second, none
  late, p50 3.1 ms. `aquarium/service/tests/swim_plain.py` is the numpy original, which the compiled loops must match (`test_swim.py`).
- A fault found on the way: the fins and the tail's lean answered the very last step's turning rate and chattered (the blacktip's roll rate
  reversed on 91% of steps; about 0.1 degree a step, unseen, but false, and it made two identical runs drift apart). The fish now feels its
  turning `swim.LAG` = 0.1 s late; reversals 3 to 6% of steps. The measure is a test, and every other body's own reflex should be put to it.
- Other scenes import `swim.py` (docs/AQUARIUM_DAY.md, "How animals move"): its names and arguments are settled; do not change them.
- Not done: the arch of the spine and the roll are not drawn (the record has no room; small); the tests in `test_bigtank.py` run the old motion.

**Live since 24 Dec 05:56** (the lead published the whole `/Game/Aquarium/BigTank` folder and `BigTank.umap`; nothing else was needed): the new
light and water, the new skins, the trevally. On the Lab's two screens at 2560x1440: 60 frames a second, render thread 13.3 ms, card 9.1 ms
(about 5 ms to spare); from the reef to the big tank about 8 s; the world p50 3.8 to 4.5 ms, none late. Live frames:
`C:\Users\Greg\Pictures\Big tank\Live on the Lab - *.jpg`. The engine draws both windows as one view family (`sm.OneFamily=1`): if a still
and the live picture differ, try 0 first.

**Look.** Round one e0afbb37c; round two (shafts as one additive sheet, specks in the water, the water's own light moved behind the lamps so a
far animal is darker than the water behind it, range 4.07 stops) is in the working tree and the project, published, not yet committed. Target
numbers and the photographs' measures: `big-tank-rendering.md`; measuring tool `aquarium/tools/bigtank_look.py`. Switches if a screen drops
frames: the first number of `BT_SHAFT` or of `BT_MOTE` in `bigtank_export.py` to 0, then `bigtank_export spec` and a queue job (`level`, `live`).
Seen live and in hand (24 Dec 06:10): a hard level line where the surface meets the far water; a thin dark strip at the right edge of the right
window; a hard dark band above the far sand; hard-edged shadows; the set's textures stream in over the first seconds; red is lost too early
(a sand tiger at the glass is grey-green, a real one warm tan).

**Skins.** Round one c48682aef; round two (sharks, turtle, manta with new head fins, all judged beside photographs:
`Real or engine 2 - *.jpg`, `Manta * - photo left, engine right.jpg`) published, not yet committed. In hand: eyes, colour at the glass, the
trevally (too pale and flat live).

**More fish.** 48 trevally live since 24 Dec 06:00 (row in `aquarium/scene/big-tank.json`, e5ecaf1b9; world `bigtank_school.py`). Live they
scatter too much (headings 60 to 180 degrees apart) and some pitch steeply: in hand. Their bodies on the swim core (`propel` "school"): in hand.

**Keeping apart, for animals that move by their bodies** (`bigtank_shark_swim.py`): the world's last resort reaches such an animal as a wish
(`nudge`) and as the gap to the nearest skin (`bump`). The shark gets clear by itself: it holds the way out for about a second, that comes
before its lap, and it may turn 2.5 times harder and climb steeper than it cruises (`BERTH` 1 m, `HOLD`, `SHARP`, `STEEP`). Inside `BUMP`
(25 cm) two bodies are pressed apart by a force, as the glass presses. Before this a blacktip slid along the rising turtle 1 to 3 cm off for
three seconds, turning to and fro. After: nearest skins over 150 s, 19 cm and more.

**Unreal jobs** go through the lead's queue (`aquarium.tools.unreal_jobs add big-tank ...`, `aquarium/handover/WORKING_ON_PC22.md`); nobody
takes the lock. Every job leaves the project whole and the level in live form, so a publish can be taken between any two.

**Scene change.** Quick change is live (the engine opens the other level itself): about 8 s to the big tank, 7 s back.

## Where it stands, 24 Dec 09:27 (read this first; it replaces the 06:30 list below where they differ)
- **On the TVs:** still the 05:56 publish. The project is several rounds ahead. The working tree's world code is live at each change to the big tank.
- **Usage limit, 07:45:** all eight helpers stopped mid-round; resumed 09:15 to 09:25 with their own files.
- **While anybody watches an aquarium, no big tank job runs** (the reef ran at 36 frames a second under our jobs, 24 Dec 09:25). `bigtank_cpu.sh`
  waits by itself; add no Unreal job either.
- **Sharks** (uncommitted, `bigtank_shark_swim.py`): the glass, the sand and the surface now come before every other wish; giving way looks along
  both animals' curving paths; a big turn keeps to one way round. Measured with `python -m aquarium.tools.bigtank_meet` (three seeds, 4 min each):
  glass 0, near misses under 10 cm 4 (8 before), all with a manta, which still follows its path and sees nobody. Last fault: the sand tiger's tail
  6 cm into the sand when it noses up from the bottom; a fix is in the tree, not yet measured.
- **Tests at 09:20:** swim, sharks and turtle pass; failing: that sand case, and three of the school's (its round is unfinished).
- **The pictures as they were at 07:45** (my reading of the stills): the light now has a top and an underside; the turtle, grouper and fusiliers read
  as animals; the trevally has a gap between body and tail.

## Rounds running, 24 Dec 06:30 (read this first if you pick the tank up)
Committed and pushed to here: 37e0a2a64 (the sharks' keep-apart, the turtle's and school's own swimming behind `propel`, the trevally row at
21 cm) and d28d8b2eb (the helpers' Unreal rounds as built in the project). The live scene's `propel` is still `shark`.
- **Tests:** `test_bigtank.py` and `test_swim.py`, 21 passed on that tree. Nearest skins over 150 s: 24 cm (manta and blacktip). The runner's
  own loop for 60 s: 60 messages a second, none late (median 4.5 ms; the slowest 1% were 25 ms with seven helpers loading the machine).
- **The `live` step failed for a quarter of an hour** (05:55 to 06:10) because the trevally row asked 30 cm where its mesh allows 21. A row's
  `wpo_cm` is the mesh's figure, never a guess; `bigtank_still --steps live` says what each mesh allows.
- **Not yet published** (the project is ahead of the TVs): skins round three (sharks tan under the warmer lamp, eyes, the trevally's first
  mirror), the manta's skin round two, the turtle's move shader with its flipper trim. One publish message to the reef's lead when look 3/4,
  skins 4 and manta skin 3 have all reported.
- **Helpers running:** look 3 then 4 (the surface's hard line, the right-edge strip, soft shadows, light dapple on the animals' backs, rock
  and sand); skins 4 (the trevally's mirror flank and shape, the turtle's head plates, flipper scales and shell, the sharks' pectorals);
  manta skin 3; manta on the swim core; turtle round two (its pose compiled, the breath, a turn without the skid, then it may go into
  `propel`); school round two (its fish on the swim core); a fusilier school (new: `aquarium/handover/wip/fusilier/row.json` when done);
  a giant grouper on the swim core (new: `aquarium/handover/wip/grouper/row.json`).
- **To switch a kind onto its own body:** its helper's whole-tank check clean in a scratch scene, its tests, the runner's loop none late;
  then add its name to `tank.propel` in `aquarium/scene/big-tank.json` (read at each change to the big tank; no publish, no restart).
- **To add a species:** its mesh published first, then the row.
- **Review page:** cards `bigtank-live-1`, `bigtank-swim-2`, `bigtank-skins-3`; no answers yet at 06:25.

## Open

1. **Models:** Digital Life's manta `73e539c7ac5940e5aad4c58257df9725`, green turtle `c90a930f8b2a4cc8bc516742a0df01d9`, bronze whaler `0dcb30735efc4472a68bc4ae4f6b9ed8`, whale shark
   `8893d07e44964a8a934521e06cf51854` (CC BY-NC, downloadable). They need the Sketchfab token, which is not in PC22's `.env` (`docs/PC22_AQUARIUM.md`, section 1; the owner has the passphrase).
   `assets_sketchfab.py` refuses non-commercial licences, so these need a fetch of their own.
2. **Turtle's stroke:** measured in van der Geest 2022 (doi 10.1038/s41598-022-21459-y) and its robot (doi 10.1038/s41598-023-37904-5: 0.23 beats a second, three tenths of it stroke, the rest glide;
   read only as search extracts). Both pages refused automated reading. arXiv 2602.21389 gives no angles; its code, github.com/zpatty/drl-turtle, may.
3. The trevally school; a whale shark does not fit a tank this size (12 m deep from the glass).

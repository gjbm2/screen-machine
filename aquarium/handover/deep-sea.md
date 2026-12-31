# Deep sea (`deep-sea`): what we are making

Run 1 of the aquarium day, 24 Dec 2026, 03:25 to 04:30. One builder, offline. No Unreal, no models, no world, no motion yet.
What existed then: the film and its frames, photographs, a grey layout through both real windows, and card 1 for the owner.

**Where it stands (25 Dec, run 5, after the engine stage).** Motion, shapes, world and the mends are done offline. The engine stage brought the meshes and maps into
`/Game/Aquarium/DeepSea/`, made the materials and the level, and drew the left TV in Unreal three times (`wip/deep-sea/engine.md`, rounds 1 to 3). The water's
middle is now the film's in scene light; the anglerfish was still pale grey in the last still, and the cause of that was found and corrected in files
(the water's colour loss counted the room's air, the lamps were 4.5 times too strong), but those corrections are not yet seen in the engine: the build
session stopped answering at 11:35 while our next still waited. Not yet in the same league as the live scenes; no card, no chooser still.
Read `wip/deep-sea/engine.md` first, then `together.md`, `mend.md`, `world.md`, `shapes.md`, `motion.md` and `keeper.md`.
The numbers live in `aquarium/scene/deep-sea.json`; where this note gives others (lamps, water, counts, the shares under "The layout"), the file is right.
The record for the scene switch is `wip/deep-sea/deep-sea.yaml` (not yet in `aquarium/exhibits/`). "Next: in the engine" at the end is the plan.
Run 5's mend changed one behaviour: past a quarter turn of roll the anglerfish rights itself before it turns (it had hung belly up 3 to 6 % of the time).

## The brief, as `docs/AQUARIUM_VIEWS.md` records it

- The list: "Looking out of a deep-sea sphere with powerful lights into murky water. Comb jellies, siphonophores, lanternfish; from time to time an anglerfish or a giant squid. Murky and intriguing, not literally black".
- The rule for outdoor views: "The deep sea is the exception: it is a bathosphere, so its thick glass should show."
- "One space, many windows: reef, kelp forest, deep sea. Every screen looks into the same physical place from its own position in the room, so an animal leaves one screen and arrives on the next."
- The one thing that matters most: an anglerfish arriving as a dark shape into the lamps, with comb jellies, siphonophores and drifting specks.
- The first test in the brief: three lamps, haze, drifting specks and one anglerfish, beside real submersible film on the TV.

## What the TV is

A porthole of a deep-sea sphere at life size: a thick flat pane whose dark edge shows, onto open water lit only by the sphere's own lamps. Both TVs are ports in one hull, 3.98 m apart centre to centre, and look into the same water.

## The film

**MBARI, "The anglerfish: The original approach to deep-sea fishing"** (2014): https://www.youtube.com/watch?v=VqPMP9X-89o
A black seadevil (*Melanocetus*), about 9 cm long, filmed by a robot at 600 m. It reads as one shot from 0:08 to 0:32; the camera closes in between 0:11 and 0:17, and I cannot rule out a cut there.

| Seconds | What happens |
|---|---|
| 0:08 to 0:11 | A small smudge far off, only a little different from the water |
| 0:12 to 0:15 | The lure shows as one white dot, before the body has any detail |
| 0:17 to 0:21 | Close in the lamps, head on: brown skin, teeth, the dot above the mouth |
| 0:23 to 0:32 | It turns side on, its fin rays open like a fan, then it hangs head down and sinks out of frame |

Seven films were fetched small and looked at, 24 frames each. The others:
- `hGOJZsiEAC4`, MBARI, a dreamer anglerfish in 4K. The cleanest dark shape: the body is a black cut-out, darker than the water. Use 0:12 to 0:21 as the second reference. It hangs and rolls; it never arrives.
- `mt8ytyyloB0`, NOAA, "Midwater Journey" (public domain). The regular cast: comb jellies at 0:06 to 0:12, siphonophores at 0:24 to 0:36. Its water is cobalt, much bluer than MBARI's.
- `QK3sEIINkEM`, MBARI, seven anglerfishes: a compilation that includes both shots above.
- `Cl_MbvSUvTk`, `cQxzmfMU7qg`, `RZeAX0dUP0U`: anglerfish sitting on a lit sea floor. Not this view. The last shows a robot's lamps from outside as a dome of light in dark water, at 1:07 and 3:07: that is what our far lamp looks like.

Where things are (the workspace, not git): `assets/deep-sea/references/` holds `film_sheet.jpg` (the twelve frames), `film/` (both MBARI films at 720p), `photos_hero.jpg`, `photos_set.jpg`, `SOURCES_hero.txt`, `SOURCES_set.txt`, `layout_grey.jpg`, and `photos/` (140 small candidates with `candidates.json`).

## What I saw in the frames

Seen in the twelve frames, in a strip at five frames a second (0:22 to 0:26.8), and in a strip of the dreamer film. Not from papers.

**Measured off the frames** (after the web's compression, so rough):

| | Colour (R, G, B) |
|---|---|
| Seadevil film: water | (21, 30, 47), the same all over the frame |
| Seadevil film: the fish close in the lamps | (58, 45, 49). Only a little brighter than the water, and browner |
| Seadevil film: the lure | white, (255, 254, 255) |
| Dreamer film: water | (32, 60, 73) |
| Dreamer film: the fish | (16, 18, 22). Darker than the water |
| NOAA midwater film: water | (3, 24, 110) |

**Must be seen in the first ten seconds**
1. Water that is dark blue-grey and never black: a soft glow, brightest in one upper corner, falling to near dark on the other side. No hard-edged beam. Neither MBARI film shows a cone of light.
2. Specks drifting slowly, all the same way. Mostly tiny sharp points. About a dozen bigger soft discs. One or two large, soft, yellowish blobs close to the lens that cross faster.
3. The thick glass: a dark rounded edge, wider on each TV's outer side, with a thin line of caught light.
4. A little of the sphere's own gear, lit hard by the lamps, so the lamps read as powerful.
5. One living thing already there: a comb jelly near the glass, or a small dark shape far off that is not yet anything.

**What moves and what does not**
- **Does not move:** the glow (the lamps are fixed), the glass, the gear. The light on the water does not sweep or flicker.
- **Only drifts:** every speck, on one shared slow current. In the dreamer film one near blob crosses a fifth of the frame in 6 s while the fine points barely move: nearness, not speed.
- **The fish hangs.** It does not swim by bending its body: in 4.8 s at five frames a second the body never flexes and the tail never beats.
  - It turns slowly as a whole: about 40 degrees in 4.8 s (seadevil), 90 degrees in 6 s (dreamer). So 8 to 15 degrees a second.
  - It slides about a quarter of the frame in 3.4 s. The frame is about 21 cm wide at the fish, so about 2 cm a second. The camera may be moving too.
  - Any attitude: head on, tilted, head down. It does not right itself.
  - **Leads:** the head and mouth. The lure rod is stiff and rides with the head; the dot does not swing.
  - **Lags and flutters:** the fin rays. The back fin opens like a fan between 0:22.9 and 0:24.3 and half closes again. Side fins stick out like small ears and scull.
  - ~~Nothing keeps time.~~ Wrong: the rear beats steadily, about once a second (see "What kind of thing the hero is").
- **What changes as it arrives is the light on it, not how it moves.** Far: a smudge. Then the dot. Then colour and teeth, only close to the lamps.

**What kind of thing the hero is**
(Corrected 24 Dec, 09:40, from both films cut at ten frames a second; the first reading, "nothing keeps time", came from strips too coarse to show it.)
A dark, nearly weightless ball that hardly moves, pushed slowly along by its rear, which never stops: a limp wave runs out along the tapering stalk,
the back fan and the tail fan, one beat in 1.1 s (seadevil, 9 cm) or about 0.7 s (dreamer), snaking in an S. The stalk swings 20 to 40 degrees each
way, the soft tips more. It makes about a tenth of its length a second. The side fins flutter at about the same pace. Mostly head down, any attitude;
the whole fish turns at 8 to 15 degrees a second. The hard part besides: how a dark body reads as it crosses our light.

## What each animal does all day

Nothing is staged (`docs/AQUARIUM_NEW_SCENE.md`): each kind has habits and urges with their own clocks; what a TV sees follows from how many there are. Numbers marked "film" I read off the frames; "note" are from `research_notes/Aquarium views/deep-sea.md`, whose sizes and rates I trust and whose picture of the movement I do not.

| Animal | All day | Numbers |
|---|---|---|
| **Anglerfish** (hero) | Hangs and waits; it is an ambush hunter. Alternates long hangs with slow sculling to a new place. Holds any attitude. Flicks the lure now and then. Takes no notice of our lamps (film). Would lunge at prey that comes within a body length | Hangs 12 to 164 s, sculls or bursts 13 to 453 s, a lure flick 0.23 to 0.56 s (note, from a 2026 study of robot film). Slides about 2 cm/s, turns 8 to 15 degrees a second (film) |
| Comb jellies | Glide without pause, beating eight rows of combs; the rainbow shows only where a lamp catches the rows. Carried by the current; shrink from a touch | 8 to 16 cm; under 2 cm/s (note, a guess); stock for 1 to 4 in view |
| Small siphonophore (*Nanomia*) | Swims a stretch by pulsing its bells, then hangs with its threads spread to fish; bolts when touched | 20 to 40 cm; cruises 65 mm/s, bolts at 157 mm/s (note, measured) |
| Long siphonophore (*Apolemia*, *Praya*) | Drifts as one long rope, slowly coiling; only part of it is ever in a window, and it can be in both at once | 8 to 30 m (note) |
| Lanternfish | Hang head up or head down in loose groups, tip and dart | 5 to 8 cm; groups of 10 to 40 (note) |
| Specks | Fall, and ride one shared slow current | about 1 mm/s fall (note); three sizes (film) |
| Giant squid | In the owner's list, "from time to time". Not in this run or the next | note, section 3 |

**The research note is older than the nothing-staged rule.** Its "sample hour", "one big event at a time", "a visitor every 4 to 7 minutes" and "if nobody has seen a squid in two hours, the next slot is one" are schedules. Do not build them. Build stock and habits, and count what each TV sees. Its lamps going down for a minute is a clock of the lamps, not of an animal: the owner's choice, below.

## The layout

Tool: `aquarium/tools/deep_sea_sketch.py`. **The numbers are in `aquarium/scene/deep-sea.json`** since 24 Dec, afternoon (eye, glass, water, lamps, gear, animals): the tool, the world
and the films all read them there. Two things below are no longer so: the mast's thin cable is gone (it crossed the fish as a dark bar in every film), and the water is near black with a
trace of blue, as the seadevil film's (the keeper, `wip/deep-sea/keeper.md`), not the dreamer film's teal. The shares and codes below are from before that; the new ones are in `wip/deep-sea/world.md`.

```
PYTHONPATH=. chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.deep_sea_sketch [--width 400] [--out x.jpg] [--bare] [--slope] [--no-marks]
```
It takes 8 s of processor at 400 px a window, and about 3 minutes of wall time on tonight's load.

- **Windows:** from `views.windows(scale=1.0, eye_back, eye_drop)`, with the eye from the room's own record, as the big tank does. Eye 2.50 m from the glass, 6.5 cm below the TVs' middle. Left TV (south-screen): glass x -2.81 to -1.17, eye x -1.08. Right TV (north-screen): glass x +1.17 to +2.81, eye x +0.91.
- **The sight lines part.** Each eye stands inside of its own pane, so the left TV looks out to the left and the right TV to the right. Nothing between x -1.2 and +1.2 is ever in view. That is where the far lamp hangs, unseen by both.
- **Glass:** 22 cm of acrylic, which looks 15 cm deep. Corners 18 cm. Looked through at an angle, the edge shows on each TV's outer side and along top and bottom; the inner side shows almost none.
- **Lamps (four; since 24 Dec, 20:00, the keys hang further in and are wider, 36 degrees, so that the first metre behind both windows is lit right across, and the mast lamp is a third weaker):** a key above the outer top corner of each window, out of sight, half brightness at 28 to 30 degrees, crossing the sight line about 2 m out; one wide fill low between the windows; one mast lamp at x 0, 4.2 m up and 9 m out, shining back and down.
  - The note's key (18 degrees, crossing at 3.5 m) lit nothing in the first metre behind the glass. A fish at 0.7 m was unlit. Widened and aimed nearer.
- **Water:** the note's sums (light scattered once, absorption 0.22 / 0.05 / 0.012 per metre, haze three times clear ocean). No sea bed, no surface.
- **Gear, plain solids:** left TV, a guard rail low across the outer two thirds with one pod on it. Right TV, the corner of a sample tray, a float on a post, and the mast's thin cable rising towards the inner top corner.

**Measured shares** (720 px a window; the stand-ins left out of "open water"):

| | Left TV | Right TV |
|---|---|---|
| Rim (thick glass) | 12.7% | 13.1% |
| Set (the sphere's gear) | 3.6% | 2.9% |
| Floor | 0% | 0% |
| Water surface | 0% | 0% |
| Open water | 78.0% (83.7% without the stand-ins) | 82.6% (83.9%) |
| Water's green code: median, darkest tenth, brightest tenth | 52, 39, 86 | 45, 33, 74 |
| Water by thirds of the picture, left to right | 44, 50, 71 | 62, 43, 37 |
| Median water colour | (26, 52, 60) | (21, 44, 52) |

- The glow is in each window's inner top corner, and the dark is on the outer side. The two pictures mirror each other, which ties them to one lamp.
- The water sits at the dreamer film's level, inside the note's target of codes 30 to 85. It is brighter and greener than the seadevil film's.
- **Stand-ins for scale** (grey ovals, not part of the set):
  - A 45 cm fish 0.7 m behind the glass is 22% of the picture's width. Code 21 against water at 46: a clear dark shape.
  - A 9 cm fish at 0.7 m is 4% of the width.
  - A 45 cm fish at 5 m in front of the far glow: 9% of the width, code 85 against 92. Barely there.
  - A 45 cm fish at 3.5 m inside a key's beam: 12% of the width, code 50 against 45. Slightly brighter than the water, not darker.
  - At 7 m it was lost altogether (48 against 48, in an earlier round with brighter keys).
- **So in this haze a body is a clear dark shape only within about 3 m, and only outside the key's beam.** Further off, the lit water in front of it washes it out. The arrival has to be judged moving, in Run 2.

**The other options, kept cheap**
- `--slope`: a sea bed climbing away to a ridge. Floor 14.1% (left) and 16.4% (right), open water 69.8% and 67.4%. It reads as a faint paler band across the bottom fifth.
- `--bare`: no gear. Open water 87.3% and 86.8%.
- A 12 cm pane: the rim comes to about 7 to 8% (worked out, not drawn).

**Looked at by me:** the layout at 400 px (three rounds) and at 720 px, and the slope at 320 px; not the bare one. Nobody else has looked. Grey only: colour, brightness on the wall, bands in the dark and the encode are only seen in Unreal.

## What this view needs from the shared work

1. **No tank shell.** No daylight, no sea surface, no sand.
2. **Lamps.** Up to four lamps, each with place, aim, cone, colour and brightness, reaching the fog and every animal's material. And lamplight that dims and turns blue with distance from the **lamp**, which the engine does not do (note, section 7). There is no lamp control at all today.
3. **The window edge, thick and uneven.** The portal step draws a slim frame, the same on every side. This view needs about an eighth of the picture, wider on each TV's outer side, drawn from the room's eye.
4. **Strands** (the jellies' points message and their limp-thread solver): one chain of about 40 points for a small siphonophore, about 300 for the long one. The long one must be able to lie across both windows.
5. **Specks:** the jellies' fine particles through the depth of the water, lit by the lamps instead of glowing, with one shared current.
6. **The scene's record:** scale 1.0, the eye from the room as the big tank has it, no day file.
7. **The count of what each TV sees** (the big tank's encounters tool), with "a clear dark shape" as one of the things counted: within 3 m and darker than the water behind it.

**For each animal, beyond position, attitude, stroke phase and strength:**

| Animal | Needs |
|---|---|
| Anglerfish | About seven numbers, no bones: jaw gape, the rod two ways, back-fin fan, two side fins, tail fan. Its attitude must be free in all three turns: it hangs head down |
| Comb jelly | None. The comb wave runs in the material from the phase; lobe opening rides on strength |
| Small siphonophore | A chain of about 40 points |
| Long siphonophore | A chain of about 300 points, lit along its length |
| Lanternfish | None: the reef's fish record |
| Specks | None each. One current for the scene |

## The owner's choices, and which I took

| Choice | Took | The other |
|---|---|---|
| How big the anglerfish is. The film's fish is 9 cm; at life size that is 4% of the picture's width even at the glass | The film's own animal, a black seadevil, 44 to 60 cm long with its tail (since 24 Dec, 15:50: `wip/deep-sea/shapes.md`). Larger than the kind grows, 18 cm: the size is the football-fish's | Life size. One number, `length_range` |
| Sea bed or open water | Open water on every side, as in the film and the note | `--slope` |
| The sphere's gear outside | A little, low and in the outer corners | `--bare` |
| How thick the glass looks | 22 cm: an eighth of the picture | 12 cm: about a fourteenth |
| How dark the water is | The seadevil film's dark navy (the keeper, 24 Dec, 15:32; Run 1 had taken the dreamer film's teal-grey) | The dreamer film's |
| Lamps going down for a minute now and then | Not yet; lamps stay up | Later, as the lamps' own clock |
| The eye | The room's own, 2.5 m back, as the big tank | The service's default, 2.0 m back |

## The photographs

Open licences only (iNaturalist CC BY and CC BY-NC, Wikimedia Commons CC BY, CC BY-SA and public domain). 18 of the anglerfish: both kinds, side, front, three-quarter, mouth, from above, from below. 24 of what else the glass shows: comb jellies, three siphonophores, marine snow in lamplight, a titanium sphere's ports, Beebe's bathysphere. Title, author, licence and link for each are in the two `SOURCES` files beside the sheets. I looked at every candidate and at the card's sheet of 18; the two full sheets come from the same tool and I did not open them.
- Nearly all anglerfish photographs are of dead, collapsed fish on a tray. Only the films show the living shape: round and tight.
- Wikimedia's search refused requests tonight ("too busy", then 429). Its categories answered. iNaturalist was quicker and had the fresher animals.
- Not found with an open licence: a photograph from inside a sphere through its port, or a lamp's glow in mid-water. The films cover both.

## Next: in the engine

Done (25 Dec, engine stage, `wip/deep-sea/engine.md`): bring, materials, the level, an empty still and a hero still of the left TV, five queue jobs. The
light was mended in files: `LIGHT` times the shared post's exposure (`light()`), the fog's phase matched to the film tool's (`scatter_scale`),
`VOLUME` 4.5 on the fog's in-scatter, the albedo by name, the port's lip dark metal, and every shader's water path counted beyond the pane only
(`DSW.beyond`). The anglerfish's skin is v2 (its normal map, shut mouth and gills dark, a darker wet rod and fans, a moving dither on the fans only).

Next, one job at a time, with `PY="$HOME/.venvs/sm-aquarium/bin/python -m aquarium.tools.unreal_jobs"` and the stage's own script for an armed still
(copy it from `engine.md` "How to run"):

1. **The hero again with every material rebuilt** (job 25-114300-deep-sea was waiting for this when the session stuck; if it is still there, wait for it):
   materials, level('south-screen', 'hero'), still, EXR armed. Judge: the anglerfish's skin near the film's (58, 45, 49) and brown, not grey; the
   lanternfish not white cut-outs; the comb jellies not flat rings; the blue glow outside the lip in the outer top corner (bloom?).
2. **The right TV without animals** (`level('north-screen')`): the water as even as the left's, the rim.
3. **The motion clip** of the left TV from the tape (`deep_sea_engine.py tape 1 160 14` is already written):
   `scene_still --module aq_deep_sea --name deep_sea_e_motion_s --steps level,still --size 1280x720 --call "level=film('south-screen')" --call "still=clip({out}, {w}, {h}, frames=120, cost=True)" --cost --rest "level('south-screen')"`.
   Look at consecutive frames for tears, pops and ghosts; the GPU time per window from its cost.csv.
4. Then the chooser still, the card's clip and the record into `aquarium/exhibits/` with the picker's entry and its setting `lamps`.

# Cichlid tank (`cichlid`)

**The rules that outrank everything below (owner, 24 Dec, 09:25 and 09:35).** The screen IS the front glass of the tank: 1.65 x 0.93 m, edge to edge; no rim, hood, lamp, stand, shelf, room wall or drawn glass edge.
The container shows from inside: both end walls from the picture's edges, the back corners, the sand against the glass, the surface from below. Each TV is seen by somebody standing in front of it:
`panes.panes(scale=1.0, eye_back=1.5, eye_drop=0.065, strength=0.0)`, written once, in `aquarium/scene/cichlid.json` (`eye_*`), which the sketch, the films and the world all read.

Run 1 (24 Dec, 03:25 to 04:48) wrote this note; Run 2's motion stage corrected it on 24 Dec from 09:37: the tank, the eye, the layout, and what the film shows (looked at again at its full rate). Nothing here has run in Unreal.
"Seen" below means I looked at the film's frames, whole and in crops. "Notes" means `research_notes/Aquarium views/cichlid-goldfish-cylinder.md` part A (its marks: measured, reported or guessed).
The movement: `aquarium/handover/wip/cichlid/motion.md`.

## The owner's brief

- The list (`docs/AQUARIUM_VIEWS.md`, section 1): "Pale stacked rock, dozens of electric blue and yellow fish, always squabbling".
- The rule for indoor tanks: "You can see it is a container: walls and corners, the lamps, the water's surface, the edge of the glass. The TV should read as a window into a real space, not a screen."
- A tank per screen: "Each screen has its own enclosure. No two screens ever show the same layout; two variations on one theme are fine."
- Nothing is staged: "Animals are animals ... The point is to configure and parametise a system and have the interactions emerge."
- The brief (section 3): each fish works its own patch, grazes, and now and then sees off a neighbour. First test: a rock pile, one lamp and sixteen fish, watched for ten minutes on a TV.
- **The one thing that matters:** a Lake Malawi mbuna working its patch of pale rounded rock, grazing, and now and then seeing off a neighbour.

## The film

**"underwater - African mbuna Malawi cichlids - round rocks aquarium hardscape"**, channel Cristi, 2016, 40 s: https://www.youtube.com/watch?v=HKDAhA_sqyY

- A home tank filmed from inside the water. Pale rounded stones with green on their tops, white sand, forty or more blue, barred, yellow and orange fish, a dark back.
- **Its telling seconds: 0:14 to 0:18.** Twelve frames, a third of a second apart, are on the card.
  - 0:14.0 to 0:16.0: the hang. A big blue fish, a dark one behind it and a barred one at the stone's foot hold their places for two seconds.
  - 0:15.72 to 0:15.90: the dart (corrected: it is not the big blue's). A smaller blue fish that hangs on the right darts 1.3 lengths down to beside the big blue, 35 degrees nose down, in about a fifth of a second, and stops level. The big blue flinches and drifts off, slowly.
  - 0:16.0 to 0:17.3: the giving way. A yellow fish comes onto the stone face where a striped blue one hangs. Beside it the yellow tips nose-down and leaves underneath. The striped one stays.
  - 0:16.6 to 0:18.0: the barred fish swims up at 40 degrees at its ease, then bends into a C and turns about 150 degrees on the spot in half a second (corrected: this was first read as a bite).
- Ten candidates were fetched and looked at as frame sheets. Why this one: the owner's words nearly exactly (pale rounded rock, dozens of blue and yellow), and a still camera, like our window.
- **Two more clips, kept beside it for Run 2:**
  - The bite itself, through a tank's front glass: "Malawi mbuna grazing algae from rocks", https://www.youtube.com/watch?v=n3mDIA7pqfQ , 0:00 to 0:06. Fish of 6 to 10 cm on boulders of 30 to 50 cm.
  - A real border dispute in the lake, on pale rounded boulders: "Wild Mbuna Fight", https://www.youtube.com/watch?v=kugZAWtnHzQ , 0:17 to 0:35. Not fetched at full quality; a small overview sheet only.
- Where they are (not in git): `<workspace>/assets/cichlid/references/` (`film/`, the frame sheets, the photographs).

## What I saw

**What the TV is.** The front glass of a rock tank, at life size, the whole picture. Both end walls, the back and the surface from below are in the picture; you stand in front of it.

**What must be seen in the first ten seconds.**
1. The inside of a glass box: both end walls, the back's corners, the bright ruffled surface from below along the top, the sand against the glass.
2. Pale rounded stones heaped on white sand, bright on top, dark gaps between.
3. Colour at once: electric blue, blue with black bars, lemon yellow. Twenty or more fish in view.
4. Most fish under way, round the stones and through the open water above them, the others hanging close to a stone.
5. One fish tipping onto its nose to bite the stone.
6. One fish making another give way: a tip-away or a short dash. Never a chase round the tank.

**What moves and what does not (seen).**
- The stones, the sand and the pipe do not move. No current shows. A few pale specks drift.
- **Corrected, 24 Dec evening (the keeper's count, and frames one second apart laid on each other with the camera's drift taken out, 0:03 to 0:32):** about two fish in three move more than half their length in a second, and nearly all of those in open water. "Still 70% of the time" in `motion.md` was read off the few large ones near the camera.
- **A fish swims slowly and smoothly, or hangs, drifting a little:** a half to one body length a second, nose along its way (up to 40 degrees up or down), the tail swaying so little that it hardly shows, the body gently curved in a turn. Turns under way take about a second for 60 degrees.
- While it hangs the body is straight and level, or tilted by 20 to 45 degrees. The belly fins hang under it as pale blades; the side fins are clear and hardly show.
- **A dart is rare:** one in four seconds among some ten fish that can be judged. 1.3 lengths in a fifth of a second, and it stops dead.
- A turn on the spot, when it wants to go the other way, is one quick bend into a C: about 150 degrees in half a second.
- **To graze** (the grazing clip, 0:00 to 0:07) it puts its mouth on the rock and stands out from it, at 45 to 90 degrees to the face, whichever way up that makes it: nose down on a top, level or nose up on a side. The mouth stays near one spot for one to two seconds while the rear of the body swings slowly from side to side, then it works along the face a fraction of a length and goes on, for many seconds, without backing off.
- The large ones stay within a body length or two of rock. The yellow, orange and small blue ones fill the open water above it.
- Several fish graze one boulder two or three body lengths apart without a quarrel.
- **Not seen in this film:** a chase, a fight, a fin display. I looked at 2 s steps over the whole 40 s and at the twelve frames. The seeing-off comes from the giving way at 0:16 to 0:17, from the wild clip (two barred males circling head to tail over one boulder for about a minute, within two or three body lengths of one spot, while the fish around them go on grazing), and from the rates in the notes.

**What kind of thing the hero is.**
A small deep body that hovers on its side fins, on a short leash to its rock. It holds station a few centimetres off the stone, moves about at an easy swim, slowly, and noses into the rock to graze. The full beat of the tail is for the sudden dash only.
The wrong model would be "a fish that swims along with a beating tail and turns now and then". That gives laps of the tank. Everything this fish does is measured from the nearest rock face.

**What each animal does all day.** Numbers are from the notes unless marked seen. Rates are per fish.

| Animal | All day | Numbers |
|---|---|---|
| Ground-holding males (cobalt zebra, red zebra, demasoni): 2 to 5 a tank | Keep within their ground round one stone or cave. Graze it in bouts. Hang at a lookout between bouts. Meet a fish that comes onto the ground with fins up, side on, or with a short dash; more so its own colour and the next in rank. Never go for a senior. Go into the cave at dusk or when startled | Ground 0.17 to 0.40 m2 (radius 0.23 to 0.36 m); our tank's floor is 1.07 m2. A bout is 3 to 10 bites, each a hold of 1 to 1.5 s (seen). Dash 20 to 40 cm at 4 to 4.5 body lengths a second, under a second. Display 2 to 5 s. Top fish 2.5 times as active as the average, the lowest 0.3 |
| Cobalt zebra, 10 to 12 cm | As above if it holds ground. Otherwise roves the pile and grazes where it is let | Males keep 0.9 to 1.24 m apart in the lake: one or two ground-holders of this colour a tank |
| Demasoni, 6 to 7 cm | Keeps to the clefts and the stone faces. Quarrels most with its own kind | Twice as likely to pick its own colour |
| Yellow lab, 8 to 10 cm | The mildest. Picks at rock and sand, and crosses the open water more than the others (seen: the yellow and orange ones are the fish above the stones) | Cruise about 20 cm/s |
| Red zebra, 10 to 12 cm | As the cobalt; the orange accent | |
| Pale females and young, 5 to 8 cm | Drift above the rock, graze where nobody objects, give way to everyone | |
| Every fish | Grazes most of the day. Gives way before contact to a senior. Colour follows rank: seniors bright with dark bars, juniors pale, changing over 2 to 5 minutes. Dawn takes 20 minutes; at dusk they go down into the rock and the open water empties | Chase 2.1 to 3.3 per 10 minutes, display 0.5 to 1.6, give way 0.4 to 1.0, mouth fight 0.02 to 0.06. Of what follows a meeting: give way 17%, display 23%, chase 58%, fight 2%. 60 to 70% of fish within 10 cm of rock (a guess in the notes; the film agrees) |

For 28 fish in one tank at 0.6 of the measured rate (what is counted now, with 32: `wip/cichlid/world.md`): a dash about every 13 s, a display about every 35 s, a mouth fight about every 15 minutes. One dial scales them all. If it is too quiet or too rare, change the dial or the stocking, never the outcome.

No fish knows where the glass is. No turns, no schedule.

## Photographs

Two contact sheets and a sources list (title, author, licence, link) in `<workspace>/assets/cichlid/references/`: `photos_fish.jpg` (24: demasoni, cobalt zebra, yellow lab, red zebra from the side, head-on, from above, in the hand, and nose to the rock), `photos_set.jpg` (18: the lake's pale rounded boulders, caves, algae lawn, light ripples; rock tanks, one whole on its stand), `SOURCES.md`. All from Wikimedia Commons and iNaturalist, CC0, BY, BY-SA or BY-NC.
- **Missing:** no photograph from straight underneath. A fish near the surface is seen from slightly below; the hand-held ones are the nearest to it.
- Commons' search refused this PC twice ("too many requests", then "too busy") while several sessions were asking. Listing by category worked.

## The layout, grey, through both TVs

Tool: `aquarium/tools/cichlid_sketch.py` (ray casting; a few seconds of processor). It writes the layouts, the tank and the eye once; the motion and its pictures read them from there. The windows are `aquarium/service/panes.py`'s.

**The tank, the same box for both screens:** 1.65 x 0.93 m of glass, 0.65 m front to back (it looks 0.48 m: water is drawn 1.36 times shallower), about 1000 litres. The surface meets the glass at the picture's top edge and shows
from below; the sand is 2 cm deep at the glass and 10 cm at the back, and meets the glass along the picture's bottom.

**Measured, as shares of each TV's picture, from the standing eye:**

| | Left TV (`south-screen`): "the slope" | Right TV (`north-screen`): "the island and two channels" |
|---|---|---|
| What it is | One long heap, high on the left, running down to open sand on the right; a tall stone at its front | An island in the middle on one standing stone, a low reef on the left, a corner heap on the right, sand channels between |
| Boulders | 36, the highest 0.76 m above the tank's floor | 32, the highest 0.74 m |
| Floor (sand) | 9% | 10% |
| Open water (the tank's back seen through water) | 27% | 30% |
| Surface, from below | 12% | 12% |
| Set (rock) | 34% | 29% |
| The two end walls together | 19% | 19% |

- Both end walls show alike, from the picture's edges, and the back's four corners. Nothing else is needed for it to read as a tank.
- An 11 cm fish at the glass is 7% of the TV's width; at the back 5%.
- The boulders are half-widths of 5 to 18 cm, set by a seed inside each heap: right for a fish to hang beside, not the final stones. Some balance on one another as no real heap would: the stones' own stage puts that right.

## What this view needs from the shared work

- **The tank shell, from inside:** both end walls, the back panel (deep blue or black), the sand against the glass, a flat ruffled surface along the top that is a mirror from below, the lamps' light coming through it. Two enclosures well apart in one world, each seen through its own TV by an eye in front of it. The 1.36 depth squash with the real eye.
- **Lamp control:** brightness for dawn and dusk (`gaps-and-answers.md`, section 6).
- **For each fish beyond the record** (position, attitude, stroke phase and strength): three small numbers. Bar darkness (rank colour), fins up (display), and hover or dash (which fins are working, so the shader moves side fins while it hangs and the tail when it dashes). No bones, no long tail. Tell the lead before 11:00 of the day this is built.
- **Rounded pale boulders** have to be made: none of the free scans is the right shape (notes, A5). A distance grid of the pile for the fish, and the reef's ways through rock (`world/way.py`) for the caves.
- The reef's sand and rock shaders as a start. The scene's record file for the switch. The machine-wide processor wrapper. The tool that counts what each TV sees.
- The fish generator (`aquarium/tools/assets_fish*.py`): four liveries already tried in `research_notes/Aquarium views/prototypes/cichlid/`; recognisable, not yet convincing.

## The owner's open choices, and what I took

1. **The tank's size.** Settled by the owner: its front glass is the TV. Front to back 0.65 m (looks 0.48 m).
2. **The tank's back.** Took a deep blue lit back (the brief's fish stand against open blue water). Other: black, as in the film. A colour, settled at the first still in the engine.
3. **Two communities or one.** Took a different lead colour in each tank: left blue and barred, right yellow and orange. Other: the same mix in both. A table of counts.
4. **The eye.** Settled by the owner: somebody standing in front of each screen.
5. **How lively.** Took 0.6 of the measured rate, with one dial. Other: the full rate.
6. **Stocking.** 32 fish a tank, five of them holding ground (24 Dec evening; 28 left the clear water thin beside the film, and with 36 a step took longer than the 6 ms it may). The first test stays at sixteen.
7. **How green the stones are.** Not taken yet: the film's stones are green on top and bare at the sides; the brief says pale. Proposed: pale buff with a thin olive film on the top faces only.

## Next

The movement and world stages are done: `aquarium/handover/wip/cichlid/motion.md` and `world.md` (what was built, each round beside the film, the hour's counts, what is still wrong).
The set in the tables above is the first layout. The stones are now the shapes stage's settled heaps (`aquarium/scene/cichlid_stones.json`), and the world, sketch and films stand on those.

1. The shapes stage's fish and stones, then the engine. A fish's numbers beyond the record are listed in `world.md`.
2. After any change to `cichlid_stones.json`: run the world's tests and one counting piece again (commands in `world.md`); the fish find their places on whatever stones are there.
3. The scene's record (`aquarium/exhibits/cichlid.yaml`) and its line in `aquarium/service/tests/test_scenes.py`: neither is this view's builder's file.

## Files

- In git's tree: `aquarium/scene/cichlid.json` (every number) and `cichlid_stones.json`; `aquarium/service/world/cichlid.py` (the world), `aquarium/service/tests/test_cichlid.py`; `aquarium/tools/cichlid_sketch.py`
  (the set in grey), `cichlid_motion.py` (the movement stage's model: now the measure), `cichlid_draw.py` (pictures and films), `cichlid_film.py` (the world as a take), `cichlid_encounters.py` (the hour's count); this note and
  `aquarium/handover/wip/cichlid/`.
- Not in git: `<workspace>/assets/cichlid/references/` and `<workspace>/assets/cichlid/motion/` (takes, sheets, films), and the cards `<workspace>/review/cichlid-1-film/` and `cichlid-2-clip/`.

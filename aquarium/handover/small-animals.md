# The small animals: butterflyfish, hawkfish, fire gobies, moray, tree worms, watchman gobies

24 Dec 2026, PC22. **In the live reef since 07:46**, all six seen through both Lab windows, at 60 frames a second. Every shader of theirs compiles with Microsoft's compiler (`python -m aquarium.tools.shader_check`) and in Unreal.

| Who | id | How many | Module | What they do |
|---|---|---|---|---|
| Blacktail butterflyfish, *Chaetodon austriacus*, 13 cm | 17 | 3 pairs | `butterfly.py` | Each pair has a stretch of reef. A fish picks a coral, swims round the others to it, looks it over, nips five or six times, goes on; its mate notices and follows. Neighbours that meet stare, circle or chase, and part. Asleep in the coral at night |
| Freckled hawkfish, *Paracirrhites forsteri*, 13 cm | 18 | 4 | `hawkfish.py`, `perches.py` | Sits propped on real coral, shuffles, turns its head to passers-by, hops to another seat about 8 times in 10 minutes. From a hunter into the nearest hole. At night in a hole |
| Fire goby, *Nemateleotris magnifica*, 7 cm | 62 (variant 1: the hole) | 2 pairs | `firegoby.py` | Hover a hand's breadth over their hole, head to the current, picking plankton, flicking the tall fin. Sink when a hunter is about, bolt in when it is near, come out head first, the bolder one before the other |
| Laced moray, *Gymnothorax favagineus*, front 60 cm | 63 | 1 | `moray.py` | Head and neck out of a hole in the rock, breathing; turns to what passes, draws back from a big fish, bolts from a shark. Every 15 to 50 minutes it leaves and turns up at another of its six holes. Mostly away at night |
| Christmas tree worms, 1.4 to 2.8 cm | 64 | about 145 on 13 boulder corals | `treeworm.py` | In within a tenth of a second when a fish or its shadow passes close, one after another as it goes by; out again by stages over a minute |
| Yellow watchman goby, *Cryptocentrus cinctus*, 8 cm, and tiger pistol shrimp, *Alpheus bellulus*, 3.7 cm | 65, 66 (variant 1: the burrow) | 2 pairs | `watchman.py` | The goby on watch at the mouth; the shrimp shoves sand out behind it, one feeler on the goby. A flick of the tail sends the shrimp in, a fright both. The burrow is plugged at night |

Nothing is timed or staged. The windows are asked only at the start, for where each lives.

## How they are built in

- 17 and 18 are cast: rows in `species.json`, slots in `animals.py`. The rest are **settled** (`service/world/settled.py`), as the anemones are: one list, its order the order of the slots, the same one in the world (`sim.py`), in the runner's parent, which makes the roster, and in `unreal_run.record_fish`. Another settled animal is one more in that list: `live(w)`, `rows`, `groups`, `who`, `control_list`, `spots`.
- **They keep apart** by `spots()`: worms keep off anemones and the moray's holes; burrows off those and the worms; the fire gobies' holes off all of them; hawkfish seats and the butterflyfish's mouthfuls off everybody's. `test_small_animals.py` measures it on the built reef, and that a butterflyfish or a wrasse passing low over the worms sends them in.
- What a record's fields mean for each: `docs/AQUARIUM.md` section 3.

**When the reef or its meshes change:** `scene/moray.json` holds places to the centimetre: run `tools/moray_holes.py` again (about 20 minutes) or there is no moray, silently. `scene/coral_tops.npz` (`tools/coral_tops.py`), `scene/boulder_skins.npz` (`tools/boulder_skins.py`) and `scene/coral_mouths.json` (`tools/coral_mouths.py`) follow the coral meshes, not the layout. Gobies, worms and watchmen find their places by themselves.

## What they cost

**0.65 ms a step together** (24 Dec, busy PC: median 6.55 ms against 5.9 without them, three runs each on changing cores; the live runner: median 6.6, 99 in 100 under 15.3, none of 7600 steps late). A step has 16.7.
The fire gobies, the moray and the watchmen step 30 times a second (`settled.Half`), by turns; the message in between carries the middle of two steps, a sixtieth late, so they are drawn at 60. A new settled animal in plain Python belongs in a `Half` too. `halfway` is compiled: in numpy it cost more than it saved.

The reef starts in 22 to 24 s as before; the first start after a publish takes 60 to 80 (Unreal reads the new slot and makes its shaders).

## Look without Unreal

`tools/butterfly_film.py`, `hawkfish_film.py`, `firegoby_film.py`, `moray_clip.py`, `treeworm_clip.py`, `watchman_look.py`: each says at its head how. The meshes come from `tools/assets_{butterfly,hawkfish,firegoby,moray,treeworm,watchman}.py`.

## Seen in Unreal

Through the Lab windows: the hawkfish, the worms, the gobies at their burrow and the butterflyfish read at once. The fire goby's collar and the burrow's edge do not show. The moray is at its best in hole 1 (left window, out over the sand), where it begins; from behind, in hole 3, it can pass for a sponge until it turns, and holes 4 and 5 are far in and dark: `Moray.liking` sends it there rarely.

## Known faults

- Butterflyfish and fire goby: pectoral fins are opaque, clear in life. Watchman goby: back fins always up, gills and mouth still. Hawkfish: eyes and gill covers do not move.
- Fish go round the moray's head (`school.py`, `_round_the_moray`; goals before its face are moved, `features.py`, `keep_off`): sent straight at it, 0 of 89 swam through, 19 of 89 before. It never catches anything. Between holes it is simply absent.
- Passing fish come within millimetres of a sitting hawkfish now and then. It can hop through a coral recruit or rubble: those are not in its height maps.
- Watchmen are 2.3 m behind the glass: no smooth sand nearer. The goby is about 70 pixels long there, the shrimp 30.
- Tree worms look like paper from nearer than a metre; the right window's nearest are over 2 m off.
- The butterflyfish's grounds are far smaller than in life, to fit what the windows show.
- The angelfish's mouth is a few millimetres further from its coral with the butterflyfish about: `test_features_more` is at its limit with or without them.

## Known, and guessed

Known: a hawkfish's 8 moves in 10 minutes and its corals (Coker 2017, PLOS One, PMC5268474). Butterflyfish: 10 to 14 bites a minute (Tricas 1989), pairs feed more (Sci Rep 2018, s41598-018-24412-0). Worms: 3 to 100 s until out again, longer with neighbours (Pezner 2017, Behav Ecol 28:154). Goby and shrimp: the partnership, the feeler, the tail flick (Karplus & Thompson 2011, through newer papers), the shrimp's lag behind the goby (Franco 2024, Anim. Behav.), hiding times (Polverino 2024, PMC10932700).
Read only as abstracts or summaries: a fan worm's 27 cm/s; the moray's shelters and its nights out (Copeia 2003); *C. austriacus*' pair territories (Righton & Mills 2006); what the fire goby eats and that it flicks its fin (FishBase 6629).
Shapes and colours: photographs of living animals on Wikimedia Commons and iNaturalist, for reference only; no picture is in a texture. Butterflyfish iNaturalist 353566401, 200083088, 326809219; hawkfish Commons, Maldives, Madagascar, Zanzibar, Red Sea; fire goby Commons page 193403646; worms Commons "Christmas tree worm party" and six more.

**Guesses**: nearly every distance at which one of them takes fright, how long the gobies and hawkfish hide, how often the shrimp comes out, the moray's breathing (0.36 a second) and stays, the worms' share of each colour and all of their night, the size of the butterflyfish's grounds, all speeds into a hole but the worms'.

# BEHAVIOUR. How an animal decides, where it goes, and how it keeps off things and others.

VERDICT: one behaviour engine can serve the eight scenes still being built: kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium and penguins. It is urges and habits as data, plus small habit functions. The big tank can join later, animal by animal. The live reef's brain.py and the jellies stay apart: the reef drives a different body model (aim and hold), and a jelly chooses only once per beat.

KEEPING OFF needs two methods, not one, because there are two kinds of body:
(a) HOVERERS stop, back up and turn on the spot. They look round now and get a wanted velocity. Best version: kelp.py:151 _wants.
(b) CRUISERS cannot stop. They forecast both tracks some seconds ahead and choose a turn and climb. Best version: tools/bigtank_ahead.py:109 Ahead.
Forcing the two into one gives the part with a dozen switches.

WANTS OR PUSHES: keep-off and give-way are always WANTS. A push exists only where skins already touch: a spring, a last resort, counted. This follows the owner's ruling that animals move only by their own bodies.

WHAT A HABIT LOOKS LIKE: a row of numbers in the scene file, plus a pair of functions.
- begin(w, i, row) -> bool looks before it acts. False means not now, look again in a few seconds.
- go(w, i, t, dt) -> bool says whether it is still at it.
- It writes only wants. Hoverer: spot, face, pitch, pace, avoid, still. Cruiser: turn, speed, climb.
- It never writes a position, and never asks what a TV sees.

COMMON LIBRARY (three or more scenes need each): choose a place; hang; peck in bouts; see off and yield; breathe at the surface; rest and sleep; look about.

HOME: aquarium/service/world/tank_life.py, already named for this in docs/AQUARIUM_DAY.md. At about 11:00 on 24 Dec the file did not exist and its notes folder (handover/wip/tank-life) was empty, so all of this is still to be made there.

BASIS: I read code only. I ran and timed nothing, so statements about speed are judgements unless marked as somebody's measurement.

24 Dec, about 11:00. One reader's side-by-side comparison of every scene's code. Line numbers move: the builders are editing. Where `docs/AQUARIUM_PLATFORM.md` differs, that rules.


## The urge engine: clocks and needs, a weighted choice of what to do next, one thing at a time, events that an animal takes up by itself, night factors, and a history that can be counted
**make one**, medium. Nine separate schedulers do the same four things: wait, choose, look whether it is possible, do it until done. The real differences are only the clock's shape (fixed range, exponential, or a need that grows) and what is done, and both fit as data plus a function. Seven scenes have already converged on urges with clocks written as numbers. The six at motion stage have not yet written their world versions, so this is the cheapest moment.

Written in:
- home-reef, `aquarium/service/world/home_reef.py:179 _Mind, :377 TangMind._next, :1251 event, :1196 note`: One mind object per animal, fed by its row's urges / reacts / night. Weighted choice for the tang, separate clocks for the others. An event is left in `asked` and taken up at the animal's next thought. Thinks are staggered across steps (:1140). Counts and history built in
- kelp, `aquarium/service/world/kelp.py:669 _urges, dispatching to _urge_shoal :424, _urge_posts :459, _urge_territory :507, _urge_perch :564, _urge_lanes :613`: One function per way of living, run over a whole kind at 2 Hz; everything else is data in scene/kelp.json. One night and liveliness factor for all (_lively :649). No weighted choice between unlike things: a kind has one way of living plus side clocks
- big-tank, `aquarium/service/world/bigtank.py:297 _urges; tools/bigtank_turtle_swim.py:733 _feel, :759 _choose, :696 tell`: World level: one clock per animal (act.gap_s), weights (act.do), a look first, a retry in 5 to 12 s, and the lower rank breaks off when two committed animals will meet. The turtle has its own: needs as levels (air, tired, keen), a priority order, and an event that only changes how it feels
- cichlid, `aquarium/tools/cichlid_motion.py:487 Mind, :563 think`: Needs that grow by rates (hunger, restless, temper) and trigger at a level. States hang / approach / tip / bite / dart. Runs in Python for every fish on every body step
- goldfish, `aquarium/tools/goldfish_motion.py:489 Mind, :512 _next`: Weighted choice of hang, look, roam or browse when the last is finished. No needs, no other fish, no night
- planted, `aquarium/tools/planted_motion.py:337 Mind, :378 think; :547 Hops`: Exponential clocks (look, move, peck, show), each scaled by the fish's own temper and running down only while it hangs at ease. Tetras: arrays with one kick clock each
- deep-sea, `aquarium/tools/deep_sea_motion.py:594 Habits`: Poisson clocks over arrays, writing turn / go / tilt. Several run at once (hang, tilt, lure, fans), no single current activity
- terrarium, `aquarium/tools/terrarium_motion.py:586 Mind, :613 think`: Roam, breathe, bask, lie. A breath clock that overrides, and an effort debt: heave until spent, then a long pause
- penguins, `aquarium/tools/penguins_motion.py:418 Mind, :450 think`: Poisson chance per look (dt / mean) for going under, coming up, looking and shifting; modes afloat / under / coming up; about 10 looks a second
- reef, `aquarium/service/world/brain.py:106 decide, with habits in features.py, butterfly.py, hawkfish.py:413, watchman.py:609, firegoby.py:187`: One `until` time per animal over arrays; a priority chain by species when it runs out; whole groups can be set at once. Writes aim and hold modes for animals.py, not wants for a swimming body

**Start from:** home_reef.py:179 _Mind with World.event, World.note and the staggered thinks. Add from bigtank.py:297: gap plus weights, look before acting, short retry, lower rank breaks off. From bigtank_turtle_swim.py:733/:759: needs as levels, and an event as a change of feeling. From planted_motion.py:378: each animal's own temper, and clocks that run only at ease. From kelp.py: the row format of scene/kelp.json, the night factor, and running one function over a whole kind.

**Interface:** Life(world, rows, rng), called at most 10 times a second and staggered; never at the body's own rate.
DATA per kind, in the scene file: urges: {name: {gap_s: [lo, hi] | mean_s: x | need: {rise_s, at, fall_s}, weight, first: priority, night: factor}}, temper: spread between individuals, rank.
CODE per habit: HABITS[name] = (begin(w, i, row) -> bool, go(w, i, t, dt) -> bool), with an optional break_off(w, i). A kind with many animals gives the same pair over an index array.
A habit writes only wants: w.spot[i], w.face[i] (nan = as it swims), w.pitch[i], w.pace[i], w.avoid[i], w.still[i]; or for a cruiser w.turn[i], w.speed[i], w.climb[i].
Also: event(name) asks the first free animal of that kind, which takes it up when it can; note(what, who) for history and counts; set_night(level).
Scenes supply their rows and only the habits that are theirs alone. The engine gets no argument that says where a window is.

**Risk and check:** Rates and the share of time in each habit drift when a scene moves over, so a tank becomes too quiet or too busy; or a mind left at the body's rate eats the step. Checks: the same counts before and after over several seeds (tools/home_reef_encounters.py and tools/kelp_encounters.py show the form: time in each habit, events per 10 minutes), and the world's step time measured with the full cast.

For: home-reef, kelp, cichlid, goldfish, planted, deep-sea, terrarium, penguins, big-tank (later, if wanted). Home proposed: aquarium/service/world/tank_life.py (named in docs/AQUARIUM_DAY.md; not written yet)

## The look-round for animals that can stop: go to a place and stay there, while keeping off glass, bed, surface, set and each other, fleeing by kind and giving way by rank, all as one wanted velocity
**make one**, medium. Four scenes at motion stage need this next and have either nothing or a sketch of it, and it is the part most easily got wrong (circling, dithering, a fish pinned behind a perch). kelp's has already met and answered those faults. It must be compiled once, not eight times.

Written in:
- kelp, `aquarium/service/world/kelp.py:151 _wants, with _seg :111, _round :132, _near :144`: The only complete one: compiled, 20 Hz, arrival with slack, body-to-body segment distances, flee table by kind with an alarm, give way when the other's rank is as high or higher, looks from the body and from a point ahead of the snout, moving plant columns. _near stops a thing from pushing further than the animal's own chosen place, so it does not circle for ever; _round goes on round the side it has begun. The kelp set's shapes are written into it
- home-reef, `aquarium/service/world/home_reef_core.py:164 _steer; avoidance of others in the minds, home_reef.py:307 _others`: Rock ahead of the nose moves the target out and up; hysteresis between holding and going. Others are handled by a change of place in each mind, not by a steering rule
- cichlid, `aquarium/tools/cichlid_motion.py:414 near, :428 room, :623 aim, :639 along`: Chooses places with a clear way beforehand; nothing is avoided while moving, except by springs
- goldfish, `aquarium/tools/goldfish_motion.py:524 think, :636 push`: None: one fish and an empty tank, walls by spring only. Its notes plan four to six fish with giving way
- planted, `aquarium/tools/planted_motion.py:378 think (:399-416 lonely and crowded, :449-457 way blocked, :504-516 near wall), :307 clear`: The scene gives a distance function with its gradient. A discus crowded by a senior moves off after 2.5 s; blocked ahead it stops, then gives the journey up
- deep-sea, `aquarium/tools/deep_sea_motion.py:637-657 in Habits, :713 solid`: Turns and backs away from solids, others and the glass ahead. It has no place to arrive at
- big-tank, `aquarium/tools/bigtank_grouper_swim.py:293 think`: A hoverer: hover places, gives way by predicted closest approach, eases its goal aside and back again

**Start from:** kelp.py:151 _wants with _near, _round and _seg. Solids query from terrarium_motion.py:115 _solid, the fullest: uneven bed, capsules, turned ellipsoids, box; it returns depth, way out and what it is. From planted: crowded and blocked have a patience before the animal acts. From the grouper: the goal eased aside, not jumped.

**Interface:** wants(dt, bodies, set, who) -> v (n,3), alarm (n), blocked (n); compiled, 10 to 20 Hz.
bodies: pos, forward, flow, length, girth, rank, kind, spot, pace, slack, avoid.
set, as arrays: box (glass, back, ends, surface), bed (height grid or plane), ellipsoids, capsules. Kelp's moving columns are one more array that may be empty.
who, per kind from the row: keep (from glass / bed / surface / set), apart, look (seconds ahead), flee[kind] in metres.
avoid (0..1 per animal) is how a habit says 'I mean to touch this': a bite, a perch, a clownfish in its anemone.
No scene code runs inside it.

**Risk and check:** A clownfish kept out of its anemone, a cichlid that cannot reach the stone, or hovering fish that shiver between two rules. Checks per kind, before and after: touches per animal-minute (kelp.py:788 touched), time from choosing a place to settling there, and the share of time the wanted velocity reverses. Also the fish in home-reef's anemone counted as before.

For: kelp, home-reef, cichlid, goldfish, planted (discus), deep-sea (solids and others only), terrarium (its fish, not its turtles). Home proposed: aquarium/service/world/tank_life.py; the set's shapes handed over by the scene or tank_shell.py (it already has bed and room_for_animals)

## The solids query and the last-resort contact springs, with every touch counted
**make one**, medium. The same spring at least nine times, and each scene needs it for its first world. It is also what proves the look-round works: if touches are rare, the wants are doing the job. This overlaps the BODIES system: settle there who writes it, but it should be the same shapes array the look-round reads.

Written in:
- home-reef, `aquarium/service/world/home_reef_core.py:512 _walls, :555 _bump`: Compiled springs on body ellipsoids against glass, back, sides, surface, sloped sand and rocks; stiffen with depth; skin to skin equal and opposite
- kelp, `aquarium/service/world/kelp_body.py:306; press between skins in kelp.py:220-226; count in kelp.py:788`: Skin press as an acceleration shared by mass, and a count per animal-minute
- terrarium, `aquarium/tools/terrarium_motion.py:115 _solid`: The fullest shapes, plus friction and stick for feet and shell: bodies here really do lean on things
- cichlid, `aquarium/tools/cichlid_motion.py:820 walls`: Springs, but a mouth on stone is a grip, not a collision
- goldfish, `aquarium/tools/goldfish_motion.py:636 push`: Box and bed only
- planted, `aquarium/tools/planted_motion.py:706 push, :97 overlaps`: Discus as standing plates, so two can lie closer side by side than nose on
- deep-sea, `aquarium/tools/deep_sea_motion.py:713 solid, :767 others`: Capsules and boxes; other fish as balls
- penguins, `aquarium/tools/penguins_motion.py:548 push`: Pool walls, rocks and pipe; the open water surface is handled apart
- big-tank, `aquarium/service/world/bigtank_school.py:372 _stop, :417 _press; walls in each swimming animal's step`: School: a stop and a press between fish, both counted. The big animals each have their own wall rule, sized to their body

**Start from:** home_reef_core.py:512 _walls and :555 _bump; shapes from terrarium_motion.py:115 _solid; counting as kelp.py:788 touched

**Interface:** press(bodies, pieces, set, stiff, damp, skin) -> force and moment per body piece, touches per animal; compiled, called in each body substep. Body pieces are ellipsoids (centre, half sizes) in body axes, so a discus is a thin one. A scene supplies shapes and numbers only.

**Risk and check:** A softer or harder wall shows as a fish sinking into rock or bouncing off glass, and springs run at the body's rate, so they cost the most often. Checks: deepest overlap in millimetres and touches per animal-minute over several seeds, and step time.

For: home-reef, kelp, cichlid, goldfish, planted, deep-sea, penguins (walls and rocks), terrarium (shapes; keeps its own friction). Home proposed: aquarium/service/world/tank_life.py, beside the look-round and reading the same set arrays

## The common habit library: the habits that three or more scenes need, as habit functions for the urge engine
**make one**, medium. Each of these is in three to seven scenes with the same shape and different numbers. Breathing and sleep are planned in the notes of scenes that have not written them yet. Seven habits carry most of what the tanks do; anything needed by one or two scenes stays in the scene.

Written in:
- home-reef, `aquarium/service/world/home_reef.py:341 _spot, :365 _open, :501 _ground, :640 _let_go; peck bout :442-462 and :552; see off :283 and :307; sleep :380 and :438`: Places by kind of ground. Pecks counted out in a bout. Sees off by rank inside a distance. Sleeps low on a rock, with separate thresholds for going and waking
- kelp, `aquarium/service/world/kelp.py:451 _new_post, :496 _patch, :564 _urge_perch, :658 _picks, :513-534 charge, :617-634 breathing`: Posts beside a plant, patches of a territory, perches, lanes. The charge is all data: whom, within, at, for_s, rest_s. The seal goes up to breathe when its air is short
- cichlid, `aquarium/tools/cichlid_motion.py:519 pick, :574-583 hang, :589-621 bite, :700 quarrels, :729 flee`: Best chooser of places: scores candidates by distance, already somebody's goal, ahead of the nose, level, room, clear way. Rests where it came to rest, not at a mark. Loser flees a moment later
- goldfish, `aquarium/tools/goldfish_motion.py:500 _patch, :552-563 browse`: A near or a far hop to open gravel; pecks with short turns while nose down
- planted, `aquarium/tools/planted_motion.py:362 place, :459-476 peck, :386-391 and :439-502 show, press, yield`: Places near the group at the fish's own height. A dispute is slow: show, press, and the junior leaves
- big-tank, `aquarium/tools/bigtank_grouper_swim.py:262 _pick; tools/bigtank_turtle_swim.py:759 _choose; service/world/bigtank.py:327 _wander`: Nearer places likelier. Air before sleep before curiosity. Slow random drift of each animal's own favourites
- terrarium, `aquarium/tools/terrarium_motion.py:601 somewhere, :620-633 breath, :634-639 bask and lie`: Places in water or under the lamp; breath clock 25 to 90 s; lies down where it got to
- penguins, `aquarium/tools/penguins_motion.py:459-485`: Lives at the surface and goes under for a bout; it floats up by itself when it stops beating
- reef, `aquarium/service/world/brain.py:360 _bite, :304 _bout; features.py:569 grazers, :490 _rush`: Coral menus and rushes, tied to the live reef's data and body model

**Start from:** choose a place: cichlid_motion.py:519 pick (nearer likelier, from the grouper). hang: cichlid_motion.py:574-583 with kelp's slack. peck in bouts: home_reef.py:442-462. see off and yield: kelp.py:513-534 as data, plus planted's patience and slow show, and cichlid's loser fleeing late. breathe: bigtank_turtle_swim.py:733/:759. rest and sleep: home_reef.py:380/:438. look about: bigtank.py:327 _wander, applied to heading.

**Interface:** choose(w, i, places, row): the scene gives the candidate places as arrays (point, facing, room, kind); the row gives near, ahead, level and with-the-group weights. Returns an index or none; never a place that is another's goal or has no clear way.
hang(row: still_s, slack, sway)
peck(row: bout, every_s, back_off, tilt); the scene gives the surface point and its normal
see_off(row: whom, within, patience_s, manner: dash | show, for_s, rest_s); the loser gets flee
breathe(row: air_s, up_s); the scene gives the surface
rest(row: at night level or tired, places)
look_about(row: every_s, turn, tau_s)

**Risk and check:** Every tank's fish begin to behave alike, a goldfish pecking like a tang. The numbers in the rows, and a scene's freedom to replace one habit with its own, prevent it. Check: the moving clip beside the kind's own film, as each scene does now, plus bouts, bout lengths and quarrels per 10 minutes against the scene's own table of numbers.

For: choose, hang: kelp, home-reef, cichlid, goldfish, planted, terrarium, big-tank grouper, peck: home-reef, cichlid, goldfish, planted, kelp, see off: kelp, home-reef, cichlid, planted, goldfish (planned), breathe: kelp seal, terrarium, big-tank turtle; penguins only for the rule of when, rest: home-reef, cichlid, goldfish, planted, terrarium, deep-sea, look about: all. Home proposed: aquarium/service/world/tank_life.py; a file beside it only if it gets long

## Looking ahead for animals that cannot stop: forecast everybody's track and choose the turn and climb that stays clear
**already one**, small. One module already does this for the big tank's swimming animals and no other scene has an equal. It lacks solids and an uneven bed, which the penguins' pool and the kelp ledge need. Give it those rather than let penguins and kelp grow a second one.

Written in:
- big-tank, `aquarium/tools/bigtank_ahead.py:109 Ahead, :118 steer; wired at service/world/bigtank.py:237-240`: The shared one: about ten looks a second, a fan of turns and climbs forecast for 9 s against everybody's track; the lower rank yields more. Knows the box, sand and surface, no other solids
- big-tank, `aquarium/tools/bigtank_open.py:16 way; tools/bigtank_shark_swim.py:256 _choose`: Walls only: a fan of curves scored for open water, with the animal's own drift of heading. Each kind's wish before Ahead corrects it
- penguins, `aquarium/tools/penguins_motion.py:437 clear, :486-502`: Room straight ahead and to the sides against rocks, pipe, walls, shallows and other birds; keeps to the side it chose until clear; no forecast of others' tracks
- kelp, `aquarium/service/world/kelp.py:591 _next_lane, :613 _urge_lanes`: Shark and seal follow lanes laid through the plants and use the hoverers' look-round for the rest

**Start from:** tools/bigtank_ahead.py:109 Ahead; from penguins_motion.py:486-502 the remembered side

**Interface:** Ahead(animals, set).steer(a, turn, climb) -> turn, climb, as now. New: set is the same shapes array as the look-round's, checked along the forecast; without shapes it behaves exactly as today. An animal supplies pos, yaw, pitch, bank, speed, rank, half sizes, hardest turn, steepest climb and lag.

**Risk and check:** Live big-tank paths change, or the forecast is too dear with ten or more penguins: I did not measure it. Checks: with no shapes given, the same seed gives the same tracks to the last digit; step time with 12 to 20 birds; nearest approach between birds and to rocks.

For: big-tank, penguins, kelp (shark, seal). Home proposed: aquarium/service/world/ (moved out of tools, since the live service imports it)

## Day and night: who is up, and how much each urge is turned up or down
**make one**, small. Small, and five scenes are about to write it. Separate thresholds are what keep a tank from switching off all at once, which would look staged.

Written in:
- reef, `aquarium/service/world/night.py:24 Night, :65 habits, :83 leads`: Each animal has its own threshold with hysteresis, so they go to bed one by one; a night row replaces the day's habits; beds are worked out
- kelp, `aquarium/service/world/kelp.py:649 _lively`: One factor for everybody from the night level
- home-reef, `aquarium/service/world/home_reef.py:179 (ni), :380, :438`: A factor for each named urge from the kind's `night` row; the tang sleeps
- terrarium, cichlid, goldfish, planted, penguins, deep-sea, `no code found; handover notes only`: Dusk habits are described for cichlid, planted, terrarium (the boa wakes at dusk) and penguins, but not written. In deep-sea it is always night

**Start from:** night.py:24 Night for each animal's own threshold and hysteresis; home_reef.py's `night` row (a factor per urge) for the data

**Interface:** set_night(level 0..1) on the engine; asleep(i) with the animal's own threshold; row `night: {urge: factor}` multiplies that urge's rate; an optional `rest` habit takes over when asleep. A night animal (the boa) has factors above 1.

**Risk and check:** A tank that is dead in the evening, when people watch it. Check: share of animals moving, and events per 10 minutes, at night levels 0, 0.5 and 1.

For: home-reef, kelp, cichlid, goldfish, planted, terrarium, penguins. Home proposed: part of the urge engine in tank_life.py; night.py stays as the reef's

## Being startled: whom an animal fears, at what distance, and an alarm that dies away
**make one**, small. For the tanks it is a few lines, and belongs inside the look-round as a table by kind, not as a module of its own. The reef's contagion and colony drops are richer, tuned and live: leave them. A tank with a real school can call school.py later.

Written in:
- kelp, `aquarium/service/world/kelp.py:209-213`: Distances by kind, giving an alarm that quickens it and decays
- cichlid, `aquarium/tools/cichlid_motion.py:729 flee`: Only the loser of a quarrel, after a short delay
- home-reef, `aquarium/service/world/home_reef.py:484`: The tang bolts to an open place
- planted, `aquarium/tools/planted_motion.py:558-607`: Tetras hop away from a big fish that is close
- reef, `aquarium/service/world/school.py:221 fright, :88 _copy; brain.py:464 frightened, :493 _flee; firegoby.py:205; features.py:455 hiding`: Fright passes from fish to fish, hunters are judged by speed as well as distance, fish get used to a passer-by, whole colonies drop into coral

**Start from:** kelp.py:209-213

**Interface:** Row: reacts.flee {kind: metres}; the engine gives alarm (0..1, decays) which a habit may read, and which cuts short what the animal is doing. startle(i, from_point) for a cause that is not an animal, such as a turtle dropping into the water.

**Risk and check:** Fish that share a small tank with something they fear never settle. Check: share of time alarmed, per kind; it should be small.

For: kelp, home-reef, cichlid, planted, terrarium (fish), goldfish. Home proposed: inside the look-round in tank_life.py

## Schools and groups
**leave apart**, small. Same name, four different things: a stream of points, a cruising school, a hanging cloud, and sit-and-kick. One rule set would need a switch for each. But nobody should write a fifth: a cruising school uses bigtank_school.School with a new row; a hanging cloud is the engine's `choose a place, with the group` plus the look-round; the terrarium's tetras use planted's Hops.

Written in:
- reef, `aquarium/service/world/shoal.py with shoal_core.py; school.py:172 rule; company.py:174 steer`: Hundreds to thousands of fish moved as points on a grid; and small groups that turn together by copying neighbours
- big-tank, `aquarium/service/world/bigtank_school.py:95 _flock, :252 _berth, :299 _wish, :775 wants, :579 Bodies`: A cruising school of real swimming bodies: nearest neighbours, true outlines of the big animals now and ahead, each fish's own height. Wants are kept apart from the body
- kelp, `aquarium/service/world/kelp.py:424 _urge_shoal`: A hanging cloud: each fish has its own place in a slowly moving group
- planted, `aquarium/tools/planted_motion.py:547 Hops`: Sit, then kick; no common direction; back to the others when too far

**Start from:** for a new cruising school: bigtank_school.py School; for small kick-and-glide fish: planted_motion.py:547 Hops

**Interface:** School as now, by its row in the scene file. Hops(row: kick_s, hop, near, cover) -> turn, speed, climb over arrays.

**Risk and check:** None while they stay apart. If Hops moves: distance to nearest neighbour and hops per minute before and after.

For: School: big-tank, any later cruising school, Hops: planted, terrarium. Home proposed: bigtank_school.py as it is; Hops to tank_life.py when the terrarium needs it (planted twice over, then terrarium)

## Looks general and is not
- Reef, brain.py:106 decide and its habits: looks like the general engine, but sets aim and hold modes for animals.py, not wants for a swimming body, and it is live and tuned. Leave it; take ideas, not code.
- Reef, brain.py:326 in _bout: three quarters of a resident's next places are kept only if a window sees them. handover/reef-life.md says nothing an animal decides knows where the TVs are, so note and code disagree. Must not be carried into the shared part.
- Jellies, jellies.py:1223 _programme and _near: on an 80 to 200 s timer it picks a big jelly that will drift past a window and sends it to the glass. That is staging, in a live scene. Not a pattern to share; its owner should judge it. Its plan :726 (one decision per beat, by drift, band and walls) belongs to an animal that swims by pulsing.
- Reef, streams.py:82 planning, programme.py:117-123 and way.py: visitors from the open sea, routes through coral, and a quiet time between big events. No tank has an outside for animals to come from.
- Reef, features.py: coral menus, colonies that drop into branches, ledges, outings. All rest on the reef's list of corals. The peck bout and the see-off are in the library; the rest is the reef's.
- Reef, butterfly.py:313 and meetings :393-534, hawkfish.py:413 with perches.py, watchman.py:609 (goby and shrimp), firegoby.py:187: one kind's whole way of life each.
- Home reef, ClownMind home_reef.py:192: places inside a moving anemone, and outings from it. HorseMind :589 (holding on by the tail) and ShrimpMind :660 (walking) need the engine's clocks, but their moves are their own. MandarinMind's rise at dusk :574 is one kind's.
- Cichlid, cichlid_motion.py:589-621 and hold :809: the mouth grips the stone and the body swings on it. The bout is general, the grip is not.
- Terrarium, terrarium_motion.py:659-669: heave until spent, then a long pause; and legs that hold and slip. Turtles climb over each other on purpose, so the look-round must be off for them.
- Deep sea, deep_sea_motion.py:594: the angler's tilt, lure flick and fans. It never goes to a place, so choose-a-place does nothing for it. It needs only the clocks and the solids.
- Penguins, penguins_motion.py:459-485: living at the surface, going under in bouts and floating up when it stops beating. The swim of the whole flock and going in and out by the beach are planned and theirs alone.
- Big tank: the manta's sweep, bank and over-or-under (bigtank_manta_swim.py:589-735), the shark's pass and the turtle's glass visit. Their wall rules are fitted to each body's turning circle.
- Kelp: moving plant columns and the lanes between them (kelp.py:591). The columns enter the look-round as one optional array; the lanes stay.
- Beat-and-glide patterns (kelp.py:639-644 and :681) look like habits but are how a body swims. They belong with the bodies.

## Order
- 1. The urge engine in tank_life.py, from home_reef.py:179 with the additions listed. Cichlid, goldfish, planted, deep-sea, terrarium and penguins each write a world next, and each would otherwise write its own.
- 2. The look-round for animals that can stop, from kelp.py:151, reading one set of shapes. Goldfish and cichlid have no moving avoidance at all; planted and deep-sea have a sketch.
- 3. The contact springs on the same shapes, counted, from home_reef_core.py:512 and :555. Agree with the BODIES system who writes them.
- 4. The habit library, in this order: choose a place and hang; peck in bouts; see off and yield; then breathe, rest, look about.
- 5. Night factors and the startle table. They are small, so put them in while 1 and 2 are being written.
- 6. Solids for bigtank_ahead.py and its move into service/world, before the penguins' world is written; then kelp's shark and seal.
- Order of moving over: scenes without a world first (goldfish is the simplest test, cichlid the hardest). Home-reef and kelp are the donors and already run, so they move after that and delete their copies. The big tank moves only if there is a reason. The reef and the jellies do not move.

## Not settled
- Who is writing tank_life.py, and its interface. The file was absent, and aquarium/handover/wip/tank-life was created on 24 Dec at 10:53 and is empty. Whoever it is should get this before starting.
- Speed. I ran nothing. Per-animal Python minds at 2 to 10 Hz should fit for a few dozen animals; cichlid's, run on every body step for 16 fish, looks too slow for the service. Neither is measured. Nor is Ahead with 12 to 20 penguins.
- Which big-tank animals use Ahead in the live scene. scene/big-tank.json has propel: shark, and the world gives Ahead only to animals that have a `half`. I did not trace which others get it.
- Whether the seahorses, shrimp and angler gain anything from the look-round, or only from the clocks and the solids.
- Whether one weighting suits every choose-a-place. Cichlid scores faces of stone, planted keeps to a group and a height, goldfish wants open gravel. I think weights in the row cover them; the first two scenes to move will show it.
- Whether the staged parts found in the live reef (brain.py:326) and jellies (jellies.py:1223) are known and accepted. That is for their owners.
- Not read as whole functions: moray.py, anemones.py, treeworm.py, most of jellies.py (only plan, contacts, update and the programme), kelp_body.py and tank_shell.py beyond their function lists, and the mind in tools/home_reef_motion.py, whose world version I read. Handover notes were read in part.
- Line numbers are from about 11:00 on 24 Dec. I re-checked the function names against the files then, but not every line range inside a function, and builders are editing these files.

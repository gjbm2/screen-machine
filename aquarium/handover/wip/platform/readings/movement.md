# MOVEMENT AND BODIES. All paths are under /home/gjbm2/dev/screen-machine/aquarium/ (W = service/world, T = tools, H = unreal/Shaders). Read 24 Dec, up to 10:55. At 10:54 W/tank_life.py and handover/tank-life.md did not exist yet and handover/wip/tank-life/ was empty, so what follows about tank_life is what it should contain, not a review of it.

In short: there are two families of movement. (A) The reef moves fish along their noses by rule (W/animals.py, body.py, kicks.py). (B) Every newer scene, live or being built, pushes on water through W/swim.py. The core of B is already one. The real duplicate sits on top of it: rowing side fins and the reflex that hovers, turns, backs up and hands over to the tail. That has been written seven times. The second duplicate is springs against glass, bed and stones, about ten times. The third is about to happen: eight views each need a shader that draws a rowing fish, and none exists for them. Wings, walking, bells and strands should mostly stay apart.

24 Dec, about 11:00. One reader's side-by-side comparison of every scene's code. Line numbers move: the builders are editing. Where `docs/AQUARIUM_PLATFORM.md` differs, that rules.


## A rigid body cut into pieces that pushes on water (momentum, carried water, cross-flow drag, attached lift, shedding at the tail)
**already one**, small. The only general lack found in more than one scene is the lift cap (turtle, penguins). Two other additions have one user each and belong in that scene's push: the pressure of accelerating water (W/kelp_body.py:306 _push) and small-fish laminar friction (T/planted_motion.py:539). Adding those to the core would be switches.

Written in:
- all of family B: big-tank, kelp, home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, `W/swim.py:54 (_step), :283 (Pieces), :299 (Swim)`: One compiled step, used by all of them through push= and water=. Nobody forked it.
- big-tank turtle (live), `T/bigtank_turtle_swim.py:278 (_place)`: Adds what the core lacks: a cap on a strip's attached lift (coefficient STALL 1.0, line 41), from last step's flow at the piece, by rescaling ln before each step.
- penguins, `T/penguins_motion.py:241-255`: The same cap in numpy (STALL .95, line 75), fading further as the plate goes broadside. Also scales every coefficient by how wet the piece is.
- big-tank manta (live), `T/bigtank_manta_swim.py:81 (lift_drag), :159 (_loads)`: A real wing model given through push: lift lags, stalls at 18 degrees, and the core's ideal turning couple is taken out between 20 and 40 degrees. More than a cap.

**Start from:** W/swim.py:_step as it is. Add one Pieces field, the most attached lift a piece gives, worked out inside _step where vt and vn already exist. Take the law from T/bigtank_turtle_swim.py:287-294, because the turtle is live. Leave the manta's _loads alone.

**Interface:** Pieces gains one array, `most` (default: no cap, and the code path unchanged). A scene fills it as data for its wings or flippers. Everything else stays: step(dt, water=, push=).

**Risk and check:** swim.py carries the live big tank, so the default must give bit-for-bit the same numbers. service/tests/test_swim.py holds the compiled step to swim_plain.py and the turtle to turtle_plain.py; both plain copies need the same line. The turtle can keep its own cap until someone re-films it. A changed swim.py also recompiles at the next start.

For: big-tank turtle, penguins, any later flipper or wing. Home proposed: service/world/swim.py

## A fish that swims by a wave down its spine, and its cruising reflex (turn, speed, climb in; beat, bend, fins out)
**already one**, small. The bodies are one. Two class-level overrides of GRID and one copied reflex are the only drift. The jack's version is live and tuned beside film, so it should not be merged for tidiness.

Written in:
- shared, `W/swim.py:330 (Spine), :434 (Motor)`: Middle line on 65 points. Motor holds a path, never stops, never backs, never turns on the spot.
- kelp, `W/kelp_body.py:52 (Coarse), :454-460`: Same Spine on 17 points. Sets Motor.hz0 and u0 to one number a fish, which works.
- big-tank school (live), `T/bigtank_jack_swim.py:96 (Line), :118 (Motor), :154 (_act)`: Same Spine on 33 points. A copy of the core's act with four differences: beat follows in a quarter second, a startled bend rate (`urgent`), a beat ceiling of 3.2 times cruise, skin drag falling with speed.
- planted tetras, `T/planted_motion.py:655-659`: Plain Spine and Motor with quicker bend numbers. Bursts come from Hops (:547).
- big-tank sharks (live), `T/bigtank_shark_swim.py:87, :311`: Plain Spine and Motor.
- home reef, `W/home_reef.py:953, :1209-1219`: One Spine a kind, no Motor: its own reflex drives amp, bend, arch and lean.

**Start from:** W/swim.py:Spine and Motor. Make GRID an argument so Coarse and Line are not needed. Let Motor take hertz and cruise as arrays officially, as kelp_body already does. Let new startled fish use `urgent` from T/bigtank_jack_swim.py:_act.

**Interface:** Spine(pieces, at, n, metres, envelope, pivot, wave, stations, depth, width, tall, fins=, grid=65). Motor(spine, hertz, cruise) with one number or one each; per step it is given turn, speed, climb.

**Risk and check:** A coarser grid changes the thrust slightly. Check: gait() in T/bigtank_jack_swim.py:202 (speed and swing at a fixed beat) before and after, and test_bigtank_school_swim.py.

For: big-tank, kelp, home-reef, cichlid, planted tetras, deep-sea lanternfish. Home proposed: service/world/swim.py

## Rowing side fins, and the reflex that hovers with them: hold a place, turn on the spot, back up, rise and sink level, brake, then hand over to the tail for speed or a dart
**make one**, large. All seven do the same thing: per side a push forward and a push up, a broadside power stroke, an edge-on return, a lag on effort, a blend to the tail. This is what docs/AQUARIUM_DAY.md:96-119 already asks for. It must not become one reflex with a switch per scene. The shared part is the blade, the four efforts, the four behaviours (hold, turn, back, rise) and the handover. What makes a kind itself (the ryukin's tail flick, the discus's ripples, the angler's attitude) stays with the kind and only adds its own pieces or couple.

Written in:
- kelp, `W/kelp_body.py:168 (_steer), :242 (_row), :426 (Bodies)`: Compiled, many kinds in one world, all numbers from the scene row. The wish is a velocity. One plate a fin on an arm: power stroke in any direction, edge-on return, folds to the flank when idle, both sides in step. Tail takes over above rowing pace. Fast start when frightened. Holds level by a stronger righting moment. Pitch is not steered while hovering.
- home reef, `W/home_reef_core.py:164 (_steer), :276 (_fins), :259 (_trims)`: Compiled. The wish is a place for the snout. Explicit cases: hold, pivot, back up without turning when the place is just behind, swim round. Left and right alternate. Brake by both fins broadside. Rises by tilting the stroke plane. Tips and rolls by a couple from the soft fins. The tail always waddles.
- cichlid, `T/cichlid_motion.py:117 (row), :156 (fins), :201 (allocation), :256 (Reflex)`: numpy over all fish. Three gaits: easy, dart, glide. Turns on the spot by a bent-body tail beat against a back-pull. Tips nose down by pulling back on the fins and driving the tail. A least-squares map from wanted push and turn to four fin efforts, roll first. The way a fin rows turns over smoothly (:129-137), which cured a real 120-a-second buzz.
- goldfish, `T/goldfish_motion.py:240 (pec), :334 (Fins), :394 (act)`: Fins row half a beat apart about a rest pose. The turn is a ratchet flick of the double tail, not the fins. Pitch by a bladder couple (:386) with a slow trim. Python loop per fish for the flick.
- planted discus, `T/planted_motion.py:170 (stroke), :187 (fin), :260 (act)`: Effort and stroke-plane tilt per fin, forward or back. Pitch and some thrust come from ripples along the top and bottom fins (:201). Stiff plate body with a hinged tail.
- deep-sea anglerfish, `T/deep_sea_motion.py:317 (Angler), :521 (Reflex)`: Hangs at any tilt, so its turn is shared between tail and fins by attitude. Lags of 0.4 to 1.5 s. Restless fin noise. 30 steps a second.
- big-tank grouper, `T/bigtank_grouper_swim.py:124 (_strips), :336 (step)`: One animal, Python reflex. Three strips a fin, exactly the drawn blade (bigtank_grouper.fin_frame; test_bigtank_grouper.py). Rows or flaps, one at a time, because the drawn blade has one beat for both. Travels on the core Motor with the tail otherwise still (least = -10).

**Start from:** Start from W/kelp_body.py: `Bodies` (:426), `_steer` (:168) and `_row` (:242). It is compiled, holds several kinds, takes rows as data, and already gives state() (:536) and controls() (:555). Leave behind what is the forest's: sea, _water, _floor, _axis, _push. Take from the others: back-up-without-turning, pivot and brake flare from W/home_reef_core.py:200-232; the smooth change of rowing direction from T/cichlid_motion.py:129-137, and its allocation (:201) so roll is held first; dart and glide with brakes and tip-nose-down from T/cichlid_motion.py:278; the front-and-rear couple for tilt from W/home_reef_core.py:_trims. The big tank's hoverer joins as a second blade writer (`_strips` as it is) and a slow row of numbers. Its think(), its places and its giving way stay in bigtank_grouper_swim.py. Do not hold the grouper for this.

**Interface:** Bodies(rows, lengths, X, yaw). Each step the scene writes arrays, one line a fish: want (velocity, m/s), face (heading it keeps), tip (nose angle), urgent 0..1, still, stay, coast. Then step(dt, water, push). Out: X, R, xi, state(), controls(). Data per kind: outline, fin area, length and rest pose, strokes a second, rowing pace, hardest turn, steepest slope, burst, sides in step or alternate. A helper turns a place into want and face (home reef and cichlid think in places). Code a kind may supply, at most two compiled functions: a blade writer (efforts and phase to pieces) and extra pieces (ryukin tail, discus ripples and plate).

**Risk and check:** Movement already judged beside film could go bland or start to buzz. Checks: the chatter share (share of steps where a control's change reverses sign), which nearly every scene has (kelp controls(), T/cichlid_motion.py:1078, T/goldfish_motion.py:1102, T/planted_motion.py:1113); each scene's own numbers for a 90 degree turn on the spot; and the same 12 film frames beside the old ones. Move kelp first, where the numbers must not change at all. Home reef has a finished world of its own: move it last, and only if the clownfish film is as good.

For: cichlid, planted discus, goldfish (blade and holding only), kelp, home-reef, big-tank grouper, deep-sea anglerfish (blade only). Home proposed: service/world/tank_life.py (the module being started). kelp_body.py then keeps only the forest's water, stems and boulders.

## The shader that draws a fish with a bending spine and two rowing side fins, and what the record's numbers mean to it
**make one**, medium. No view being built has this shader, so it saves the most repeated Unreal work and there is one Unreal build session. There is also a trap: the reef's M_Fish reads k as spine curvature, so a kelp or home reef record drawn with it would bend the spine by the fins' effort. The physics and the drawing must be the same blade, as the grouper's already are.

Written in:
- reef (live), `H/fish_move.hlsl:1`: K is the spine's curvature at three places. Both side fins beat together about one sweep. No normals out. Built for the reef's body.py.
- big-tank sharks, trevally, fusilier, sardine (live), `H/bigtank_shark_move.hlsl:1 (used at unreal/Python/aq_bigtank.py:265, 299, 330)`: The same middle line as swim.Spine: wave plus an even bend. Gives normals. No paired-fin movement. Already shared by four animals through spec numbers.
- big-tank grouper, `H/bigtank_grouper_move.hlsl:18-113 (unreal/Python/aq_bigtank.py:360)`: The shark spine plus side fins that row, feather and fold (`fin`, :27), reading how far along the fin a vertex is from UV2. Also a jaw and gill covers.
- kelp, `W/kelp.py:23-27, W/kelp_body.py:536`: No shader yet. k = left forward, right forward, both up. bend full = 1.3 rad.
- home reef, `W/home_reef.py:51-58, :1340-1347`: No shader yet. k = left, right, BRAKE. Stroke tilt and tail lean in x[0], x[1]. bend full = 1.5 rad, amp full = 1.4.
- cichlid, planted, goldfish, deep-sea, `handover/cichlid.md:111, planted.md:135, goldfish.md:144, deep-sea.md:155-162`: Only wish lists: two to seven numbers each, all different.

**Start from:** H/bigtank_grouper_move.hlsl without its jaw and gills. Keep its spine, its normals and its UV2 (how far along the fin, which side). Replace its fin() with the law of W/kelp_body.py:_row, so the drawing and the force agree. Grouper, sharks and trevally keep their own files.

**Interface:** Record, for every rowing fish: phase and amp the tail; bend 1 = the kind's own full bend (a material number); pect the fins' stroke; pamp how hard they work; k = left forward, right forward, both up. Extra, only for kinds that need them: x[0] left up minus right up (cichlid, goldfish and discus steady their roll with it), x[1] brake or tail lean. Per kind, material numbers: wave, pivot, full bend, fin root, rest pose, swing. Mesh rule: UV2 = (0..1 along the fin, side -1 or 1, 0 elsewhere).

**Risk and check:** The drawn fin and the pushing fin drift apart. Check: a copy of T/bigtank_grouper_check.py, which runs the shader's own text on the processor beside the Python. Live scenes are untouched because their materials do not change. Meshes made before the UV2 rule would have to be exported again, so tell the mesh builders first.

For: kelp (rowing kinds), home-reef clown, tang, mandarin, cichlid, planted discus, goldfish side fins. Home proposed: unreal/Shaders/tank_fish_move.hlsl (new), its material beside the big tank's fish in unreal/Python, and the packing as one function in tank_life.py

## What a body meets: glass, bed, surface, stones, wood and each other, as springs on its pieces; and weight without water above the surface
**make one**, medium. In the small tanks a fish is among stones all day, so this runs all the time and must be compiled. Four of the views being built still have it in numpy and would each compile their own. Leave the live big tank's five and the terrarium's alone. The terrarium's contact is what its turtles walk on, not a last resort.

Written in:
- home reef, `W/home_reef_core.py:143 (_deepest), :487 (_stations), :512 (_walls), :555 (_bump)`: Compiled. Box, sloping bed and ellipsoids. A deep body is tried at middle, back and belly. Spring stiffens past 5 mm. Skin against skin.
- kelp, `W/kelp_body.py:306 (_push)`: Compiled. Glass, ledge, spheres and moving stems, plus the swell's pressure. Counts how often steering failed.
- cichlid, `T/cichlid_motion.py:397 (Tank), :820 (walls)`: numpy. Box, sand and turned ellipsoids.
- goldfish, `T/goldfish_motion.py:636 (push)`: numpy, loop over stones. Turned ellipsoids. The gravel grips a little.
- planted, `T/planted_motion.py:97 (overlaps), :706 (push)`: numpy. A distance function for wood, discus rims, discus against discus, laminar friction mixed in.
- deep-sea, `T/deep_sea_motion.py:713 (solid), :782 (step)`: Tubes, balls and boxes. No tank box.
- penguins, `T/penguins_motion.py:548 (push)`: Floor and one wall. Above the surface a piece loses its buoyancy and its hold on the water.
- terrarium, `T/terrarium_motion.py:114 (_solid), :233 (_live)`: Compiled at 480 a second. Slope, capsules, ellipsoids and other shells, with friction that sticks. Wetness too.
- big-tank (live), `T/bigtank_shark_swim.py:334, T/bigtank_grouper_swim.py:420, T/bigtank_manta_swim.py:916, T/bigtank_turtle_swim.py:386, W/bigtank_school.py:417`: Five ways of the same springs on a flat box; the turtle also has a bed that carries it and air above; the school presses only the snout and tail tip.

**Start from:** W/home_reef_core.py:_stations, _walls, _deepest and _bump. Turn _deepest's ellipsoids by a rotation each (goldfish and cichlid need it). Add capsules from T/terrarium_motion.py:114 for wood and tubes. Take the count of touches from W/kelp_body.py:_push. For air, take T/penguins_motion.py:555-557.

**Interface:** press(swim, half, box, bed, solids, push) adds newtons to `push` and returns touch counts per body. Data from the scene: solids as rows (kind ellipsoid or capsule, centre, sizes, turn, tank), the bed's height front and back, a stiffness. Code: none; a scene with something odd (kelp stems, a swell) adds to `push` itself afterwards.

**Risk and check:** A fish that rests or feeds against a stone could tremble, or snag where two solids meet. Check: the hardest press and the touches a minute, before and after, and the chatter share for fish within a body length of a stone.

For: cichlid, goldfish, planted, home-reef, deep-sea. Home proposed: service/world/tank_life.py, reading the tank's box from service/world/tank_shell.py. Another reader may have this under world management: it should be one home, not two.

## Strands: a chain that keeps its length, carried by the water
**leave apart**, small. They share the phrase and not the physics: one drifts, one is a spring that pushes a fish, one is a buoyant branching plant, one is a drawing. One solver for all would be the dozen switches. What they do share is sending points to Unreal, and that is already one: service/shapes.py:47 (pack_shapes).

Written in:
- jellies (live), `W/jellies.py:568 (strands_step)`: No forces and no weight to speak of: carried by the water with two lags, then pulled to length from the tip up and the root down, with a fading stiffness and a slow curl. Side by side in singles, laid out for exactly 24 tentacles and 4 arms. Never pushes back.
- home reef anemone, `W/home_reef_core.py:310 (_nem) (motion stage T/home_reef_motion.py:175)`: Fat fingers sprung back to an outward fan at every joint, length changing with openness, pressed by a fish and pressing back on it.
- kelp plants, `T/kelp_motion.py:139 (step)`: Mass, buoyancy and swell acceleration. Branching ropes, floats and ribbons with faces that twist and shed eddies, tied together, stopped by rock and surface.
- reef anemones (live), `W/anemones.py:40, H/anemone_move.hlsl`: No strands at all: a shader formula from four numbers. The Python only decides opening, touch and nest.

**Start from:** Nothing to merge. For what is not written yet, start from an existing one: the deep sea's siphonophores (chains of about 40 and 300 points) from W/jellies.py:strands_step, because they only trail; long goldfish fins, if they come, the same.

**Interface:** Shared only: shapes.pack_shapes(rows, seq=, time=, epoch=). At most 80 rows of 2048 points.

**Risk and check:** If the deep sea lifts strands_step out of jellies.py, the live jellies must not be edited for it: copy the loop's idea with its own counts. Check: test_jellies.py untouched and the jellies' step time the same.

For: jellies, home-reef, kelp near plants, deep-sea siphonophores. Home proposed: each scene's own module; service/shapes.py for the wire

## The reef's own way of moving fish: along the nose, by kicks and glides, with a filmed turn
**leave apart**, small. The reef is live, liked and full of fish. At about 40 microseconds a body plus 22 for a spine and 30 for a motor (docs/AQUARIUM_DAY.md), hundreds of fish on swim.py would cost more than the whole 16.7 ms step. Moving it would also change how it looks. Hops and kicks share an idea of about ten lines, not code.

Written in:
- reef (live), `W/animals.py:52 (Animals), :160 (_move), :259 (_tick), :412 (_clear); W/body.py:36 (Bends), :102 (turn_one); W/kicks.py:39 (_start)`: No forces. Speed along the nose plus sculling, curvature pulses from a filmed turn, rock kept off by a terrain lookup. Hundreds of fish, all compiled. Some small animals and shoals are `flown` by their own modules and only write rows here.
- planted tetras, `T/planted_motion.py:547 (Hops)`: The same idea (kick, glide, look before you leap) as urges for a force body: it only sets turn, speed and climb.
- big-tank school without bodies, `W/bigtank_school.py:500 (_advance)`: Plain turning and easing, kept as the fallback when the tank's propel switch is off.

**Start from:** W/animals.py stays the reef's. New scenes start from swim.py, not from this.

**Interface:** None new.

**Risk and check:** None if left. If the deep sea's lanternfish use the reef's record, they must also use the reef's meaning of k (spine curvature).

For: reef. Home proposed: service/world/animals.py, body.py, kicks.py

## Wings and flippers: animals that fly with a pair of long blades
**leave apart**, small. Each stroke is the animal's drawn stroke, tied to its own shader and film, and each reflex steers with different parts. The physics under them is already swim.py. Only the lift cap is worth sharing (first part).

Written in:
- big-tank manta (live), `T/bigtank_manta_swim.py:92 (_stroke), :235 (Wings), :486 (WingMotor)`: Strips along a wing that bends and twists; steers by trim and by one wing sweeping wider; loops and banks.
- big-tank turtle (live), `T/bigtank_turtle_swim.py:154 (_shape), :327 (_act)`: Measured flipper beat, elbow and all; beats and glides; steers with head, rudder and an idle inner flipper; lungs; breathes and lies on sand.
- penguins, `T/penguins_motion.py:132 (stroke), :146 (Birds), :260 (Reflex)`: Its own measured beat; burst and glide; led by the neck; brakes with a wing; floats and paddles; numpy.

**Start from:** T/penguins_motion.py should compile its shape() the way T/bigtank_turtle_swim.py:154 and :278 do. Copy the pattern, not the stroke.

**Interface:** The shared contract is the one they already keep: write Pieces, call Swim.step, give record().

**Risk and check:** None if left apart. Penguins in numpy for ten birds may not fit the step beside a pool: time Pond.step before building the world on it.

For: big-tank, penguins. Home proposed: each animal's own swim file

## Walking and climbing
**leave apart**, small. A 1.5 kg turtle hauling itself over another needs contact forces; a 5 cm shrimp does not, and should cost nothing. The shared idea (phase advances only with distance walked) is one line.

Written in:
- terrarium turtles, `T/terrarium_motion.py:183 (_feel), :233 (_live)`: Legs feel for a hold, pull with real force, slip and stick, on slopes, logs and other shells, wet or dry; the body is a swim body at 480 steps a second.
- home reef shrimp, `W/home_reef_core.py:721 (_walk)`: A place moved at walking speed over ellipsoids and sand, gait phase by the way walked. No forces.
- reef pistol shrimp (live), `H/pistol_move.hlsl:1 (feet planted by phase), driven by W/watchman.py`: The shader plants the feet; the world only moves the phase with the way walked.

**Start from:** New small walkers from W/home_reef_core.py:_walk. New heavy ones from T/terrarium_motion.py:_live.

**Interface:** None.

**Risk and check:** None if left.

For: terrarium, home-reef, reef. Home proposed: where they are

## Small sums everybody copied: wrapping an angle, a clip for single numbers, facing and axes from yaw and pitch, a rotation to the wire's quaternion; and the chatter check
**make one**, small. Not worth a job by itself. Worth writing once inside tank_life.py while it is being made, so the views' world stages use it instead of carrying their copies over. Existing live modules should not be touched for it.

Written in:
- nearly all, `wrap: T/bigtank_behave.py:32, T/cichlid_motion.py:183, T/goldfish_motion.py:330, T/planted_motion.py:110, T/terrarium_motion.py:531, W/animals.py:48, W/compiled.py:54, W/kelp_body.py:158, W/hawkfish.py:42, W/firegoby.py:53`: The same sum. Compiled in the W ones, numpy in the T ones.
- nearly all, `quaternions: W/bigtank.py:154, W/home_reef.py:158, W/anemones.py:32, W/moray.py:71, W/kelp.py:764-777 (scipy), W/bigtank_school.py:563 (_record)`: Same result by six ways; moray's and the school's are quick, the anemone's uses eigenvectors (done once).
- being built, `chatter: T/cichlid_motion.py:1078, T/goldfish_motion.py:1102, T/planted_motion.py:1113, T/deep_sea_motion.py:1122, T/penguins_motion.py:903, T/terrarium_motion.py:848; W/kelp_body.py:555`: Same question, each over its own list of controls.

**Start from:** W/compiled.py:43 (clip), :54 (wrap) already exist compiled: import them. W/bigtank_school.py:563 (_record) for packing a whole group quickly.

**Interface:** records(X, R, state, extra) -> an array of protocol.rec_with(n). chatter(log) -> share of steps each control reverses.

**Risk and check:** A sign slip in the quaternion mirrors a turn. Check: one body pitched, yawed and rolled, old packing against new, to one count in 32767.

For: cichlid, goldfish, planted, deep-sea, penguins, terrarium. Home proposed: service/world/compiled.py for the sums; tank_life.py for records() and chatter(controls)

## Looks general and is not
- Goldfish: the ryukin body, double tail fan and its ratchet flick (tools/goldfish_motion.py:164-330 and the flick inside Fins.act, from about :440). It looks like a general tail; no other fish has a tail that opens, shuts and turns the fish by one-sided flicks.
- Goldfish: the bladder's shifted gas (tools/goldfish_motion.py:386). A pitch couple like home reef's _trims, but slow and with a trim that learns; it is what makes the nose-down wobble. Share the way it is applied, not the law.
- Planted: the discus's running ripples and stiff plate (tools/planted_motion.py:201, :208). Used for pitch and slow thrust by this fish alone. Its contact with other discus (:97) is for flat plates, not for bodies in general.
- Planted: laminar friction for 3 cm tetras (tools/planted_motion.py:539). Right for them; the trevally's falling skin drag (tools/bigtank_jack_swim.py:154) is another law for another size.
- Deep sea: turning by whichever fins can do it as the fish hangs (tools/deep_sea_motion.py:521-592). It reads like a better hover reflex; its lags of up to 1.5 s and head-down hang would ruin a cichlid.
- Kelp: the swell's pressure on a body and the stems that sway with the swell (service/world/kelp_body.py:113, :297, :306). Looks like general water; every indoor tank has still water or a pump.
- Home reef: the seahorse (service/world/home_reef_core.py:612 _horses). An upright body with a back fin and a tail grip; nothing else is like it.
- Home reef: the pump's gusts and the lee behind the anemone (service/world/home_reef_core.py:31, :63, :93). Water, not movement, and tied to one tank's layout.
- Home reef: the anemone's crown (service/world/home_reef_crown.py:52, :66). The layout its mesh and its fingers agree on.
- Jellies: the bell and its vortex rings (service/world/jellies.py:301 bell_step, :433 body_step). A sheet of 16 meridians pushed by its own jet; swim.py's rigid frame with pieces cannot be it, and it should not try.
- Moray: the spine that slides out of a hole (service/world/moray.py:49, unreal/Shaders/moray_move.hlsl). Called spine, but it is a curve anchored at a lip, with no swimming in it.
- Big tank: the grouper's drawn blade (tools/bigtank_grouper_swim.py:124). It must equal its own shader to the digit, so it stays as that kind's blade writer inside the shared hoverer.

## Order
- 1. The rowing hoverer in service/world/tank_life.py, lifted out of service/world/kelp_body.py (Bodies, _steer, _row). Before anything else, agree with its builder that this is the starting point. It saves the world stage of cichlid, planted and goldfish from compiling a reflex each, and gives the grouper a home later.
- 2. The meaning of the record for a rowing fish, and the mesh's UV2 rule, on one page, today. It costs an hour, and home reef (k[2] is a brake) and kelp (k[2] is up) already disagree. Meshes are being made now.
- 3. The tank fish shader (tank_fish_move.hlsl) from bigtank_grouper_move.hlsl with kelp's blade. Five views need it, there is one Unreal session, and nobody has started one.
- 4. Glass, bed, stones and each other as compiled springs, from service/world/home_reef_core.py (_walls, _deepest, _bump). Cichlid, goldfish, planted and deep sea still have it in numpy.
- 5. The record packing and the chatter check, written while 1 is being made.
- 6. The lift cap in swim.py, when the penguins reach their world stage. Not urgent, and it touches a live file.
- Order of moving over: kelp first (its numbers must not change), then cichlid, planted, goldfish as each reaches its world stage. The grouper after it is live and liked. Home reef last, or never, if its film is not matched.

## Not settled
- What the tank_life builder has actually written: nothing was on disk at 10:54. If it began from another view's fins, the choice of kelp_body as the base should be settled with it at once.
- Whether kelp's blade, which moves in step on both sides, looks right on the clownfish and the goldfish, whose fins alternate. I judged by reading only and watched no film. A number for left against right (0 or half a stroke) should do it.
- Whether three k values are enough. Kelp gives both fins the same push up, so they are. Cichlid, goldfish and discus steady their roll with different pushes, so they need one extra number; I did not check what the live plug-in does with `extra` numbers today.
- The real step cost of a shared hoverer. The only figures I have are the note's (about 40 microseconds a body, 22 a spine, 30 a motor) and I ran nothing. Planted's 120 tetras are the tightest case.
- How many of the reef's small swimmers (butterfly, fire goby, hawkfish, watchman) hover by a fin rule of their own. I read that they are `flown` rows and that their modules move them, not their movement code. They are live and I would leave them in any case.
- The later parts of tools/bigtank_manta_swim.py (from :550), tools/bigtank_turtle_swim.py (from :505) and service/world/home_reef.py were read in outline or in part, not whole. What I say of them rests on the functions quoted.
- Whether contact with glass and stones belongs here or with the reader of world management. It needs one owner.
- Whether the siphonophores of the deep sea have been started. I found only the plan (handover/deep-sea.md:159-160).

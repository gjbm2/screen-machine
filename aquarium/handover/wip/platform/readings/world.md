# World management: World and Cast, scene file, step order, message and record, events, night, status, windows, per-screen tanks, still animals, kept worlds, counting, common tests. Paths are under /home/gjbm2/dev/screen-machine/aquarium/ unless they start with docs/. Line numbers were re-checked for most files on 24 Dec at about 10:55, while the builders were still editing. Nothing was run: every statement about behaviour or cost comes from reading.

24 Dec, about 11:00. One reader's side-by-side comparison of every scene's code. Line numbers move: the builders are editing. Where `docs/AQUARIUM_PLATFORM.md` differs, that rules.


## The base World and Cast: everything a scene's world does that is not about its own animals. It reads the scene file, makes the roster and control list, keeps the clock, settles, counts and remembers what happened, takes events, night and settings, packs the message and writes the report.
**make one**, medium. Five finished Worlds and five Casts repeat the same bookkeeping with small accidental differences: history trimmed or not, night clipped or not, `extra` listed or not, which file is read. Six more are about to write it again. The parts that really differ (who thinks when, how bodies step) are not bookkeeping and stay in the scene. docs/AQUARIUM_DAY.md plans 'the world's step, message and record' inside tank_life.py, which does not exist yet (handover/wip/tank-life/ is an empty folder made at 10:53). The bookkeeping should sit one level lower, because kelp, deep-sea, penguins, jellies and the big tank are not a tank of small fish but need it too.

Written in:
- reef, `service/world/sim.py:29 (World), service/world/cast.py:18 (Cast)`: Sub-systems staggered over 3, 6 and 30 ticks. Records come from yaw/pitch/roll in one compiled call. Has its own night, programme and still animals. The Cast makes groups by `shares`, spreads variants evenly and draws lengths, then seeds, then tints from one stream, so the order of draws is part of the look.
- big-tank, `service/world/bigtank.py:185 (World), :101 (Cast)`: One object per big animal, schools as arrays. Urges every 30 ticks, 30 settling moves. History is never trimmed. Cast scale is a unit per make; school rows come from bigtank_school.members:45. Has a live size (`set_size`:242) that nothing in the runner can reach.
- jellies, `service/world/jellies.py:1043 (World), :1007 (Cast)`: 240 settling ticks. Animals step every 2nd or 4th tick and are blended between two states. The message is STATE plus SHAPE. Cast variant is the animal's row in the points texture, scale always 1. History is never trimmed.
- kelp, `service/world/kelp.py:319 (World), :82 (Cast)`: Flat arrays for every fish; urges every 30 ticks, looks every 3, bodies every tick (`_step`:702). 180 settling steps that also advance the world's own clock. History capped at 4000. Sends a surge.
- home-reef, `service/world/home_reef.py:731 (World), :128 (Cast)`: The cleanest bookkeeping: `note`:1196 gives counts plus the last 60. Substeps come from the scene file (`_move`:1209). Each mind has its own interval. Records per species have extra numbers (`records`:1318), and the control list names them (:154). One tank per screen.
- cichlid, `tools/cichlid_motion.py:750 (World), :462 (stock)`: Steps at 1/240 s. Has only t, step and a pose dump (`frame`:872). No Cast, roster, message, events, night or report.
- goldfish, `tools/goldfish_motion.py:604`: 1/120 s; pose dump :684. The same things are missing.
- planted, `tools/planted_motion.py:624`: 1/120 s, thinks every 4th step; counts are constructor arguments; frame dump :776. The same things are missing.
- deep-sea, `tools/deep_sea_motion.py:735 (Sea)`: step(dt), driven at 1/30 s; record dump :817. The same things are missing.
- terrarium, `tools/terrarium_motion.py:710 (World), :695 (CASTS)`: 480 steps a second because of leg contacts; `keep`:809. The same things are missing.
- penguins, `tools/penguins_motion.py:516 (Pond)`: 1/120 s, thinks every 12th step; `state`:580. The same things are missing.

**Start from:** service/world/home_reef.py:World for note, counts, bounded history, per-species records with extra numbers and event handling. From kelp.py take the flat `who`/`kind` arrays, the slot-then-repo file rule (`load`:50) and the clipped night. From bigtank.py:Cast take `rows`:118 and the `<species>_<what>` event names. From jellies.py take the optional shapes part of the message.

**Interface:** BASE CAST HOLDS: Cast(seed, scene=None, path=None): scene, species (sorted by id), by_name, first, n, per-slot kind and seed, slots(name), rows(), the capacity check, roster(), and control_list() with `extra` when a row has it. One hook: members(row, seed) -> variant, scale, tint. Default: `count` of them, `length` a number, list or range, `variants` in turn.

BASE WORLD HOLDS: __init__(scene_dir, seed, views, night, scene=None) finds the scene file, makes the cast, rng [seed, 2], tick, t, dt = 1/60 and views, calls build(), then runs `settle` ticks. Also step() (tick, live(), t), night with set_night() clipped to 0..1, note(what, who) for counts and a bounded history, teleported flags cleared after a message, event(name) (unknown name raises, then ask(species, what)), setting(name, value) from a table the scene declares, message() (ready-made record arrays per species, write(), pack_state, then shapes() if any), species(), report() with the common keys (active, on, night, counts, touched) plus stats(), and touched.

A SCENE STILL WRITES, AS CODE: build() (its set, bodies, minds, starting places); live() (its own order of sense, think, act and swim, and its own substeps); write(records) (its bodies into the ready arrays); ask(species, what). Only if it needs them: surge(), shapes(), stats(), bodies() for the counter, members().

A SCENE SUPPLIES AS DATA: scene/<view>.json, its event names, settle ticks, exhibits/<view>.yaml.

No scheduler, no switches for step order and no animal logic in the base.

**Risk and check:** A live scene changes if a random draw moves or is added, or if settling advances a clock it did not before. Check: same seed, ten minutes, old and new side by side, with roster bytes and every message byte equal. The reef should not move: its Cast's draw order and staggered step are its own, and it already meets the runner's interface. Timing check: step plus message on thread_time before and after.

For: cichlid, goldfish, planted, deep-sea, terrarium, penguins, home-reef, kelp, jellies (when convenient), big-tank (when convenient). Home proposed: service/world/base.py (new and small, because no existing module can hold it). tank_life.py should import it, not contain a second one.

## Body axes to the record: turning a body's right/up/tail axes into the wire's quaternion, and rounding phase, amplitude, bend and extra numbers into the 32-byte record.
**make one**, small. Every swim.py scene has bodies as an (n, 3, 3) array and must send the same record. Three do it three ways and six have yet to. A wrong axis sign here looks like a fish swimming sideways, so it should be written and tested once.

Written in:
- reef, `service/world/compiled.py:128 (records), :139 (_records)`: Compiled, for all animals at once, but from yaw/pitch/roll and with the reef's spine curvature.
- all (plain), `service/protocol.py:95 (records)`: The numpy reference, also from yaw/pitch/roll.
- big-tank, `service/world/bigtank.py:154 (quat), :163 (_quat), :496 (message); service/world/bigtank_school.py:563 (_record)`: Axes to quaternion, compiled, one animal at a time. The school has a separate compiled version from yaw/pitch/roll.
- home-reef, `service/world/home_reef.py:158 (quats), :1318 (records)`: The same axes formula in a plain Python loop.
- kelp, `service/world/kelp.py:767 (message)`: The same job through scipy's Rotation, in numpy.
- jellies, `service/world/jellies.py:1264 (message)`: Its own numbers from a compiled `fill`; it repeats only the rounding.

**Start from:** service/world/bigtank.py:_quat, put inside a loop over animals. Take the rounding from home_reef.py:records.

**Interface:** write_bodies(rec, X, R, phase, amp, bend, pect=None, pamp=None, k=None, x=None): fills an existing record array of one species from arrays, in world metres and axes as columns (right, up, tail). It converts, clips and rounds. Scenes pass arrays only.

**Risk and check:** A quaternion's sign may flip or a value round by one count. The runner's receiver may blend between messages, so a sign flip matters. Check: 10,000 random poses, old against new, at most one count apart and the same sign rule (w not negative).

For: home-reef, kelp, big-tank (big animals), cichlid, goldfish, planted, deep-sea, terrarium, penguins. Home proposed: service/world/compiled.py, beside records()

## A tank per TV: for the scenes where each screen is the front of its own tank, which windows there are, where each tank's origin is in the world, and the tank box fitted to that pane.
**make one**, small. Four scenes still being built need exactly this before their animals can be sent at all. The duplicate-window case is easy to miss: without it a Lab screen would create a third tank with its own fish.

Written in:
- tank shell, `service/world/tank_shell.py:123 (eye), :128 (panes), :134 (fit), :139 (place)`: One pane at a time: fits the box to the pane and gives its place. Does not deal with a list of views or with duplicate windows.
- home-reef, `service/world/home_reef.py:109 (origins), :86 (shell), :92 (windows)`: The whole list: drops duplicate windows (views.py gives a Lab screen a copy of the TV's), orders them left to right, and has a fallback spacing. It uses its own Box and its own copy of the eye numbers in home-reef.json.
- planted, `tools/planted_motion.py:287 (Tank)`: Has an x0, y0 offset for each tank.
- cichlid, `tools/cichlid_motion.py:397 (Tank)`: Works in the tank's own frame with no place in the world: both tanks' fish overlap in one frame.
- goldfish, `tools/goldfish_motion.py:577 (Tank)`: The same: no place in the world.
- terrarium, `tools/terrarium_motion.py:547 (Pool)`: The same: no place in the world, and the pane stands forward of the water.

**Start from:** service/world/home_reef.py:origins for the list, duplicates and fallback, on top of tank_shell.fit and tank_shell.place

**Interface:** tanks(views, shells) -> list of (screen, origin, Shell), left to right, one per different window. The scene gives its Shells as data. Fish are simulated in the tank's own frame and `origin` is added when the record is written.

**Risk and check:** Home-reef's tanks could shift by millimetres against the built level if the pane is fitted differently. Check: origins and box corners equal to today's to 0.1 mm for the real windows, for a Lab screen's duplicate, and for no views.

For: home-reef, cichlid, goldfish, planted, terrarium. Home proposed: service/world/tank_shell.py

## The checks every world must pass
**make one**, small. The same dozen checks are written five times with different limits and clocks, and six scenes have none. One file that runs over a list of scenes gives each new one the whole set for one line.

Written in:
- reef, `service/tests/test_world.py:75 (same seed, same bytes), :453 (runner)`: The fullest: replay, step plus message on thread_time, and the runner process itself.
- big-tank, `service/tests/test_bigtank.py`: Roster, round trip, events and walls, then its own behaviour.
- jellies, `service/tests/test_jellies.py`: Times step plus message but only prints the result.
- kelp, `service/tests/test_kelp.py:93 (windows change nothing)`: The only one that proves the animals do not depend on where the windows are. Times the step only, median under 4 ms of thread_time.
- home-reef, `service/tests/test_home_reef.py`: Times the step only, as a mean of perf_counter, which other work on the machine can upset.

**Start from:** service/tests/test_world.py for replay and timing, test_kelp.py:93 for windows, test_home_reef.py for records with extra numbers

**Interface:** Parametrised over (World, Cast). Same seed gives same bytes; the parent's roster equals the child's; message round trip; unit quaternions; everything finite; the first message marks all as teleported and later ones none; every event is accepted and an unknown one raises; night 0, 1 and back; report can be sent as JSON; capacity respected; step plus message within the time on thread_time; and windows change nothing. The last is off for the reef (visitors use the windows) and jellies (detail follows the windows). What a scene's animals do, and its depth-through-things limits, stay in its own test file.

**Risk and check:** None to the picture. A shared time limit could fail a scene that is fine today. Check: print each scene's present cost first, then set the limit.

For: all scenes. Home proposed: service/tests/test_scenes.py (new), with the list of scenes read from exhibits/ plus those named there while in work

## Counting what each TV sees over an hour, for tuning numbers without staging anything
**make one**, medium. The sampling (twice a second) and the main table are the same in all three finished tools: share of time with something, something close, two together, longest empty time, share and visits per animal. Only the projection and a few extra counts differ. All twelve scenes need the table, because it is how 'nothing staged' is tuned.

Written in:
- big-tank, `tools/bigtank_encounters.py:42 (run), :26 (seen), :34 (fish_seen)`: Big animals as boxes and the school as points; counts something close within 3.0 m.
- kelp, `tools/kelp_encounters.py:43 (run), :34 (on_glass)`: Close is 2.5 m; adds a sight limit, plants passed, and the shark going from one TV to the other.
- home-reef, `tools/home_reef_encounters.py:52 (run), :31 (drawn), :38 (hidden)`: Close is 0.12 m; the picture is squashed by the water; animals hidden behind the crown are not counted; adds gusts and touches.
- deep-sea, `tools/deep_sea_motion.py:1182 (_seen)`: In-view test over recorded poses only; no table.
- planted, `tools/planted_motion.py:942 (seen), :1200 (on_screen)`: True bending of light at the glass.
- goldfish, `tools/goldfish_motion.py:1064 (on_glass)`: Its own projection to the glass.
- penguins, `tools/penguins_motion.py:716 (Glass.seen), :1054 (seen)`: Through a dome window, with its rim.

**Start from:** tools/kelp_encounters.py:run, with home_reef_encounters.py's `hidden` as an optional test

**Interface:** encounters.run(World, minutes, seed, night, scene, close, sight=None, project=None, also=None). The world gives bodies() -> (slot, kind, position, half size, doing). As data the scene gives close and sight. As code it may give project(points, pane) -> place on the glass and visible (straight, squashed, refracted or dome) and also(world, sample) for its own counts.

**Risk and check:** The numbers that the finished scenes were tuned by could shift with a slightly different test of 'in view'. Check: old tool and new tool on the same seed and hour, table against table, before the old one goes.

For: kelp, home-reef, big-tank, cichlid, goldfish, planted, deep-sea, terrarium, penguins, jellies. Home proposed: tools/encounters.py (new); the three existing files shrink to their own counts

## Live changes to a running world: settings, swell and size, as well as night and events
**make one**, small. A second and third scene now need a live setting. One general message avoids a new runner path for each. A restarted child must also be given the present values, which the runner does today for night and swell only.

Written in:
- all (runner), `service/world/runner.py:119 (set_night), :127 (set_swell), :227 and :261 (child)`: One hand-written path per thing. Swell goes to `world.water.swell` and is silently ignored by a scene without `.water`.
- reef, `service/world/sim.py:29 (its `water`)`: The only scene that swell reaches.
- big-tank, `service/world/bigtank.py:242 (set_size)`: Written and working in the world, but the runner has no way to call it.
- jellies, `handover, jellies contract section 0`: Asks for world.setting(name, value) with tank_size and how_many.
- kelp, `service/world/kelp.py:749 (swell), :762 (surge)`: Has its own swell, which the breeze does not reach; `swell` is a method that reports, not a setting.

**Start from:** service/world/runner.py:set_swell, made general

**Interface:** WorldRunner.set(name, value), kept and passed again when the child restarts. World.setting(name, value) returns False for a name the scene does not declare. The reef's `swell` becomes the first one. Settings that change the roster (how_many) must start a new epoch, so they are the service's job, not the world's.

**Risk and check:** The reef's swell could stop answering the breeze. Check: test_breeze.py, plus a child restarted with swell at 0.5 starting at 0.5. The file belongs to the reef's lead.

For: reef (swell), kelp (swell), jellies, big-tank (size), others as they need it. Home proposed: service/world/runner.py and the base World's setting()

## Keeping a world so films and sheets need not run it again from the start
**make one**, small. Once a scene has a base World its messages are the pose table, so one recorder replaces six formats, and one world_at serves any film. The live service should stay as it is: after a crash it starts again from the seed, and saving is not needed there.

Written in:
- home-reef, `tools/home_reef_film.py:42 (world_at); tools/home_reef_shapes.py:178 (world_at); service/world/home_reef.py:758 (__setstate__)`: Pickles the whole world every 10 s or 5 s, named by the source files' hashes, so a change in the code makes a new one.
- cichlid, `tools/cichlid_motion.py:882 (take)`: Keeps a table of poses, not a world: it can be played but not continued.
- goldfish, `tools/goldfish_motion.py:709 (run)`: The same: poses.
- planted, `tools/planted_motion.py:788 (tape)`: The same: poses.
- deep-sea, `tools/deep_sea_motion.py:1170 (simulate)`: The same: poses.
- terrarium, `tools/terrarium_motion.py:818 (run)`: The same: poses.
- penguins, `tools/penguins_motion.py:1036 (run)`: The same: poses.

**Start from:** tools/home_reef_film.py:world_at

**Interface:** world_at(make, t, every, sources) -> World; tape(world, seconds) -> the messages as arrays per species. A scene supplies its World and the list of its source files.

**Risk and check:** A kept world made by older code could be shown as the new one if a source file is missing from the list. Check: touch each listed file and see a new name. Films only; the live picture is not affected.

For: home-reef, cichlid, goldfish, planted, deep-sea, terrarium, penguins, kelp. Home proposed: tools/kept.py (new, one short file)

## The compiled-code cache noticing a change in another file
**make one**, small. Kelp already has the hazard, and it grows as scenes begin to call shared compiled code. A stale loop shows as a change that does nothing, which wastes a builder's hours.

Written in:
- reef, `service/world/compiled.py:28 (fast) and its source list`: Hashes a list of files into the cache folder's name, because numba looks only at the file a function is in.
- jellies, `service/world/jellies.py (cache folder __pycache__/jellies)`: Everything in one file with its own folder.
- kelp, `service/world/kelp.py:151 (_wants)`: Plain njit(cache=True), but it calls _floor and _axis from kelp_body.py: a change there can leave an old compiled loop in use.
- big-tank, `service/world/bigtank_school.py:562 and others`: Plain njit(cache=True), with its loops in one file.

**Start from:** service/world/compiled.py:fast

**Interface:** fast = compiled.fast_for(__file__, *other files whose compiled functions it calls). Used as a decorator, as now.

**Risk and check:** The first start after a change compiles for longer. Check: change a constant in kelp_body.py and see the step change; time a second start. The reef's folder name must not change, or its next start is slow once.

For: kelp, big-tank, home-reef, every scene that calls shared compiled code. Home proposed: service/world/compiled.py

## The runner, the scene's record, and the wire format
**already one**, small. Every scene that runs already uses these. One fault to mend while scenes join: the runner's parent makes the Cast from the seed alone (runner.py, `load(cast)(self.seed)`), so it reads the repo's scene file, while the kelp and home-reef child reads the published slot's file first. If the two differ, the roster and the messages disagree. The base Cast should be given the scene folder in both places.

Written in:
- all, `service/world/runner.py:57 (WorldRunner), :206 (child_main)`: One clock, catch-up, restart, epoch and once-a-second report for every scene.
- all, `service/config.py:29 (Exhibit), :59 (load_exhibit)`: One yaml per scene. Only reef.yaml and big-tank.yaml are in exhibits/ today.
- all, `service/protocol.py:32 (rec_with), :95, :110 (pack_state), :133 (pack_roster); service/shapes.py`: One format, with up to a few extra numbers per species and an optional shapes part.

**Start from:** service/world/runner.py as it is

**Interface:** As now, but Cast(seed, scene_dir). Each new scene adds exhibits/<view>.yaml and nothing else here.

**Risk and check:** The reef or big tank could read a different file than today. Check: roster bytes equal before and after for both, with the live slot.

For: all scenes. Home proposed: service/world/runner.py, service/config.py, service/protocol.py

## Windows and the eye, and the test of whether a point is in view
**already one**, small. The windows themselves are shared. What is left is the standing eye, written again in about eight places although tank-shell.json is meant to be the one place, and the haze distance in window.py, which should be an argument. Jellies' in-view test should stay: it is a few lines inside its compiled loops.

Written in:
- all, `service/panes.py:34 (panes), :52 (as_views); service/views.py:123 (windows)`: The one source of each TV's glass and eye.
- reef, `service/world/window.py:15 (Windows), :31 (sees), :38 (shows)`: Panes at any angle, and can test for rock in the way; its haze distance is fixed for the reef.
- jellies, `service/world/jellies.py:885 (in_view), :1033 (_windows)`: Only for flat panes at z = 0, called inside compiled loops.
- big-tank, `tools/bigtank_tank.py (panes, standing)`: An older window function with the room's own eye beside the shared one.
- the new views, `panes() in tools/{cichlid,goldfish,planted,deep_sea,terrarium,penguins,kelp}_sketch.py`: Thin wrappers over panes.py that repeat the same standing eye numbers (1.5 m back, 0.065 m down).

**Start from:** service/panes.py:panes and service/world/window.py:Windows

**Interface:** panes.panes() with the standing eye as its default for tank scenes; Windows(views, haze=23.0). No new functions.

**Risk and check:** A picture could shift if one scene's eye differs slightly from the shared one. Check: print each scene's eye and glass before and after; they must be equal.

For: all scenes. Home proposed: service/panes.py and service/world/window.py

## Step order and substeps
**leave apart**, small. The order is where each scene's physics is right or wrong, and the rates differ for real reasons: contacts, stiffness, cost. A shared scheduler would need a switch for each scene and would hide the order from the person who must read it. The base World only calls live() sixty times a second.

Written in:
- reef, `service/world/sim.py:61 (step)`: Staggered sub-systems at one body step a tick.
- kelp, `service/world/kelp.py:702 (_step)`: Urges, looks, gaits, plants and fish push on each other each tick.
- jellies, `service/world/jellies.py:1201 (_move)`: Animals step every 2nd or 4th tick by how near they are, and are blended.
- home-reef, `service/world/home_reef.py:1209 (_move)`: Several body steps a tick, with water pieces and an anemone crown between them.
- terrarium, `tools/terrarium_motion.py:705 (STEPS), :789 (step)`: Eight steps a tick, because legs touch things.
- deep-sea, `tools/deep_sea_motion.py:782 (step)`: Made at 30 steps a second, half the world's rate.

**Start from:** none

**Interface:** none

**Risk and check:** None if left apart. For a scene joining the service the check is its own: the same behaviour at its substep count within the time.

For: . Home proposed: each scene's live()

## Animals that stay in one place
**leave apart**, small. Home-reef shows that a new scene needs no separate list: a still animal is a species row whose code does not swim. The reef's list works and is live. For other scenes the runner already uses empty lists (settled.nobody:100), which add nothing to the roster or the control list. New scenes should follow home-reef, and the reef should keep its own.

Written in:
- reef, `service/world/settled.py:61 (Half), :87 (load), :109 (rows), :117 (groups)`: A list of five hand-made kinds beside the Cast, added to the roster by the runner. Three of them step 30 times a second with the middle sent between.
- home-reef, `service/world/home_reef.py:843 (_anemones), :1072 (_shrimps)`: Ordinary rows of the scene file with their own `make`, written into the record like any other species.

**Start from:** service/world/home_reef.py for new scenes

**Interface:** A row in the scene file; nothing extra.

**Risk and check:** None if left apart.

For: . Home proposed: the scene's own file, through the base Cast

## Looks general and is not
- Reef, service/world/programme.py and the visitors in shoal.py: looks like a general events system, but it is about shoals that come from outside the windows and leave again. The big tank, kelp and home-reef make their events by asking an animal, which is the pattern the base should take.
- Reef, service/world/night.py: beds, sleep and day.yaml for reef fish. For the others night is one number that each animal's habits read.
- Reef, service/world/cast.py:18 to 70: shares, evenly spread variants and tints. The order of its random draws sets how the live reef looks.
- Reef, service/world/settled.py: five particular kinds placed on the reef's rock, each keeping clear of the ones before it.
- Reef, SURGE as sent from sim.py: tied to the reef's soft corals. Kelp's surge (kelp.py:762) has the same name and sends its phase with a different meaning.
- Big tank, bigtank.py:327 (_wander), :343 (_give_way), :421 (_apart): how a few large animals share one tank; the numbers are for bodies of one to two metres.
- Big tank, bigtank_school.py: a good school, but its walls, ring and pilots are the big tank's. Whether schooling can be shared belongs to the behaviour system, not to world management.
- Jellies, jellies.py:885 to 1000: groups stepped by nearness, and drifting specks. It looks like a general way to save time, but it depends on each animal's own mesh detail and shape rows.
- Home-reef, home_reef.py:821 (_pump) and :834 (gust_level): the tank's pump and what it does to the anemone crown.
- Kelp, kelp.py:395 (_post), :577 (_begin_lanes): places among the plants.
- Penguins, tools/penguins_motion.py:700 (Glass): the dome window and its rim, for that view only.
- Terrarium, tools/terrarium_motion.py:547 (Pool) and its leg contacts.

## Order
- 1. Base World and Cast (service/world/base.py). Six scenes have no Cast, roster, message, events, night or report, and each would write them. Agree with whoever is starting tank_life.py that it imports this.
- 2. The common checks (service/tests/test_scenes.py), at the same time, so each scene that joins is proved by one line.
- 3. Body axes to the record (compiled.py). All six need it to send their first message.
- 4. A tank per TV (tank_shell.py). Cichlid, goldfish, planted and terrarium cannot be placed in the world without it.
- 5. The counter of what each TV sees (tools/encounters.py). Needed as soon as a scene's animals live in a World.
- 6. Give the Cast the scene folder in the runner, and general live settings (runner.py; the reef's lead owns it).
- 7. Kept worlds and the recorder (tools/kept.py), then the compiled cache's source list. Fix the cache for kelp straight away if its builder is editing kelp_body.py.

## Not settled
- What tank_life.py will hold. It is named in docs/AQUARIUM_DAY.md but does not exist; its working folder was made at 10:53 today and is empty. If its author has already begun a World, the two should be settled before either goes further.
- Whether kelp's surge phase is wrong in the picture. It differs from what the reef sends, but I did not read the plug-in's C++, and kelp's materials may expect it.
- Whether the published slot's scene files differ from the repo's now. The mismatch between the parent's roster and the child's messages can happen by the code; I did not look at the slot.
- Whether the big tank, kelp and home-reef keep within the time with the message included: the kelp and home-reef tests time the step only. The tool worlds' cost at two, four or eight steps a tick in a live service is also not measured.
- Whether deep-sea's animals move the same at 60 steps a second as at the 30 they were made with. If not, it needs either two-tick stepping with the middle sent, or new numbers.
- The task calls jellies live, but the repo has no exhibits/jellies.yaml. Its record may be waiting in a patch.
- home_reef.report() returns `mpc` gust levels (home_reef.py:1380), and I found nothing in the service that passes them to Unreal. It may be planned.
- Not read whole: the middle of jellies.py and home_reef.py's minds, programme.py, the night helpers in the reef's modules, the later part of tank_shell.py, and in the six tools anything beyond the World, Tank and Mind classes and their helpers.

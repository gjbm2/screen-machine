# WATER, LIGHT AND OPTICS.

Judgement: there should be two water families plus one shared core.
- TANKS (cichlid, goldfish, planted, home-reef, terrarium): the tank shell. It is already written, once, and takes numbers. No view uses it yet; each still has its own copy of the glass, haze and lamps.
- OPEN WATER (reef; then kelp; penguins behind its own dome; deep-sea for loss and haze only): the reef's shaders, with the numbers taken out of the compiled text.
- SHARED CORE, used by both: one moving-water function in service/world/water.py, one GPU speck material, the day's clock, and the Unreal graph, fog and post helpers.
- big-tank and jellies are live and tuned by eye. They keep their own surface, lamps and wall, and take only the plumbing and (big-tank) the specks, if a still proves equal.

What one water-and-light kit would hold, with each scene giving numbers in its aquarium/scene/<view>.json:
- `water`: surface, bed, loss rgb per metre, neutral_at, veil top/mid/low, beam colour, mirror.
- `flow`: swell trains, tide, eddies, gusts.
- `specks`: box, count, size, sink.
- `light`: sun or lamps, caustics, rays.
- `day`: which values follow the clock.
- `post`: exposure, bloom.
A tank gives its water as TS.Shell(loss, veil, lamps, ruffle, flow) instead.

What the reef's LOOK prevents today (aquarium/unreal/Python/aq_materials.py:17-28, pasted by `code` :36, `build` :234):
- 18 or so numbers (SIGMA, SIGMA_FOG, VEIL_*, SHAFT_ALBEDO, SKY, REEF_LIGHT, MIRROR, STEEP, GLINT_SOFT, CAUSTIC, RAY_*, SNOW_*, SURFACE_M) become literals inside every material: rock, sand, corals, fish, anemone, moray, sun, fog volume, backdrop, surface, snow.
- A scene may override `look`, but the result is written to the same asset names in /Game/Aquarium/Mat. So two scenes cannot show the same fish, sand or sea surface in different water, and one changed number recompiles all of them.
- This, with the NEW_SCENE section 3 rule that each scene compiles its own water, is why big-tank, jellies and the shell each forked text()/code(), a Graph subclass, tint/veil and the still tool. Kelp, home-reef and penguins would fork next.
- More reef numbers sit in shaders and C++: neutral distance 2.0 m (aq.hlsl:42), patch colours in surface.hlsl, snow box 400 cm (SMParams.cpp:336), caustic depths and an 8 m tile (SMSea.cpp:43-55).

24 Dec, about 11:00. One reader's side-by-side comparison of every scene's code. Line numbers move: the builders are editing. Where `docs/AQUARIUM_PLATFORM.md` differs, that rules.


## Water colour, loss with distance, haze and surface height as live numbers, so one set of open-water materials serves any scene
**make one**, medium. It is the largest cause of forking. Kelp, penguins and home-reef cannot use the reef's fish, sand, rock or sea surface until it is done, and each would otherwise write a fourth or fifth copy of tint/veil/fog. The formulas are the same or nearly so; the numbers differ.

Written in:
- reef, `aquarium/unreal/Python/aq_materials.py:17 (LOOK), :36 (code), :234 (build); aquarium/unreal/Shaders/aq.hlsl:36-50 (water_path, tint, veil)`: Literals compiled into every material. Loss in the fog plus the rest per material; colour is neutral 2 m out; veil has three stops by elevation plus a sun side.
- big-tank, `aquarium/unreal/Shaders/bigtank.hlsl:5-14 (path, tint, veil); aquarium/unreal/Python/aq_bigtank.py:184-213`: Same path sum. Neutral at 0 m, a different veil rule (rates below and above plus the lamp pool), its own loss, a haze body in the volume. Also literals.
- jellies, `aquarium/unreal/Python/aq_jellies.py:146; aquarium/unreal/Shaders/jellies_water.hlsl`: No fog or Lumen. A painted far wall and one exponential dimming.
- tank shell, `aquarium/unreal/Python/aq_tank_shell.py:156-159; aquarium/unreal/Shaders/tank_shell_water.hlsl`: A multiplying sheet and an additive haze sheet just inside the glass, from instance parameters. Nothing in a view's own materials.
- kelp, `aquarium/tools/kelp_look.py:~45-50 (LOSS, VEIL, SHADE, EXPOSE); aquarium/scene/kelp.json (water.sight)`: Film tool only. Loss .22/.10/.085 per metre against a sight of 12 m at 2 % (about .33) in the scene file: two different waters for one scene.
- penguins, `aquarium/tools/penguins_sketch.py:75-77 (READ, LOSS, VEIL)`: Sketch only: loss .30/.085/.080 and one flat veil colour.
- deep-sea, `aquarium/tools/deep_sea_sketch.py:41-45 (ABSORB, SCATTER, HAZE)`: Sketch only: absorption and scattering kept apart because all light is from lamps; the water has no light of its own.

**Start from:** aquarium/unreal/Python/aq_materials.py:code/build with aq.hlsl's struct. Replace the @TOKEN@ literals with vector parameters of MPC_Aquarium whose defaults are today's reef values. Take neutral_at (0 or 2 m) from bigtank.hlsl, and the one-record idea from aq_tank_shell.py's instance parameters.

**Interface:** Data: water {surface, bed, loss [r,g,b], neutral_at, veil {top, mid, low}, beam, mirror, steep, glint, caustic, rays}. The fog constant is the smallest loss; sight is worked out from loss, never given separately. The service sends them once through the existing `set` path as mpc.* when a scene opens, before the first picture. Code from a scene: none. World and grey films read the same block.

**Risk and check:** (1) The reef could shift in colour or cost more GPU time per pixel. Check: same-seed stills before and after differ by no more than two unchanged runs do, and GPU ms is the same. (2) The collection resets on a level load, so a scene could show the reef's water for a moment. Check: the first frame after a scene change. (3) A material may read only two parameter collections; count them first for the reef's animals.

For: reef, kelp, penguins, deep-sea (loss and haze only), big-tank (later, only if a still is equal). Home proposed: aquarium/unreal/Python/aq_materials.py and aquarium/unreal/Shaders/aq.hlsl; the numbers in the scene's `water` block in aquarium/scene/<view>.json

## Moving water in the world: swell, tide, slow eddies and pump gusts as one velocity at a point, which bodies, plants and specks all feel
**make one**, medium. Kelp, home-reef and deep-sea wrote the same eddy sum separately, and kelp and home-reef each wrote it twice. swim.py already takes any `water(points)`. One record with empty lists for what a scene lacks covers all three without switches. It also fixes a real fault: kelp.py:762 (surge) sends a phase that already includes the time, while the plug-in works out omega*time - phase (SMStateLink.h:45), so its plants would swing at twice the rate and a quarter turn off.

Written in:
- reef, `aquarium/service/world/water.py:28 (Water: move, sway :51, surge :55, params :59)`: One wave train of 46 m whose height and period wander; phase integrated. A tide that slackens and turns. No depth profile, vertical part or eddies. `params` is the correct wire form and takes the breeze's `swell`.
- kelp, `aquarium/service/world/kelp_body.py:95 (sea), :113 (_water), :510 (waters)`: Several linear wave trains with depth profile and vertical part, tide weaker near the bed, N eddies carried by the tide. Also gives acceleration, displacement and the slow part. Numba.
- kelp, `aquarium/tools/kelp_motion.py (sea, flow)`: The same sums again for the plant film, plus the height of the surface above a point.
- home-reef, `aquarium/service/world/home_reef_core.py:31 (_free), :131 (_water); aquarium/service/world/home_reef.py:798-834`: Several tanks at once by index. Steady drift, eddies, and pump gusts with a front that crosses the tank and small quick eddies inside the jet. No waves. Scalar function called inside the bodies' sub-steps; 18 loose arrays passed along.
- home-reef, `aquarium/tools/home_reef_motion.py:64 (Flow)`: The earlier numpy version for one anemone, with a hand-made slow region near the disc.
- jellies, `aquarium/service/world/jellies.py:118 (current), :139 (EDDY), :144 (water)`: A loop along the glass with a wandering gathering patch, made so no water piles up, plus five fixed eddies.
- deep-sea, `aquarium/tools/deep_sea_motion.py:~670-683 (DRIFT, current)`: One steady drift plus one three-part eddy field. No waves or gusts.
- big-tank, `aquarium/tools/bigtank_shark_swim.py (current)`: A level gyre about a point. The live scene file gives no `current`, so the water is still. The manta does not take it at all.

**Start from:** aquarium/service/world/kelp_body.py:_water (trains, depth profile, tide profile, eddies, acceleration). From home_reef_core._free take the tank index, gusts and scalar inlinable form; from the reef's Water take integrated phase, `params` and `swell`.

**Interface:** flow = water.Flow(spec, seed), spec = {surface, bed, swell: [[travel, period, length, heading, phase]], tide, eddies: {count, size, speed, period}, gusts: {every, shape, from, speed, shiver}}, one per tank or one in all. `at(x, y, z, t, k, F)` -> velocity, scalar njit for use inside a body's loop; `field(P, t, F, vel, acc, moved)` for arrays; `flow(P)` to hand to swim.step; `flow.params(t)` for the wire; `flow.swell` for the breeze. Code from a scene: only its own local change, applied to the result (home-reef's shelter).

**Risk and check:** Slower steps, or changed behaviour in scenes tuned on their own water. Check: with each scene's numbers and seed the new function equals the old at 10,000 random points to 1e-9 (kelp, home-reef), and the world step time is no higher. The reef's Water class stays as it is, so the live reef cannot change.

For: kelp, home-reef, deep-sea, penguins and the still tanks if they want a filter's flow, jellies' eddies (later). Home proposed: aquarium/service/world/water.py

## The inside of a tank through its glass: depth squash, end mirrors, surface from below and its ripples, waterline, lamps with net and shafts, water colour and haze
**already one**, medium. The shell covers what all five do, better than each does it, from numbers. Its module is imported by nothing but its own tools. Unreal work on these five has hardly begun, so moving now costs little.

Written in:
- tank shell, `aquarium/service/world/tank_shell.py:49 (Lamp), :62 (Shell), :134-181 (fit, place, room_for_animals, squash), :231 (Ripple); aquarium/unreal/Python/aq_tank_shell.py:183 (squash), :219 (shell); aquarium/tools/tank_shell_motion.py (Tracer)`: The full version: true Snell, mirrors, 33 ripple waves shared by world and shader, up to four lamps, air above for the terrarium. Not yet drawn in the engine.
- cichlid, `aquarium/tools/cichlid_sketch.py:39 (K), :133 (window)`: Squash only. Painted end walls (no mirror), a sine pattern for the surface, haze .55 per metre.
- goldfish, `aquarium/tools/goldfish_sketch.py:30, :41, :234 (look)`: The same with its own K and fog. Also gives depth and kind per pixel to its film.
- home-reef, `aquarium/tools/home_reef_sketch.py:35 (SQUASH), :128 (look); aquarium/scene/home-reef.json (physics.squash)`: The same again, with dark corners painted on. The squash is also stored as scene data.
- planted, `aquarium/tools/planted_sketch.py:272 (trace), :322 (window); aquarium/tools/planted_motion.py (seen, mirrored)`: True Snell and one-bounce mirrors, lamp glints in the ripples. Closest to the shell; its own lamps and per-tank loss.
- terrarium, `aquarium/tools/terrarium_sketch.py:35-36, :378 (window), :408 (bend)`: Water with air over it, pool seen from above with a Fresnel mirror, line on the glass.

**Start from:** tank_shell.py and aq_tank_shell.py as they are. From goldfish_sketch.look take the per-pixel depth and kind maps, so the views' films can draw animals into the shell tracer's picture; from planted_sketch.trace compare the glints under a lamp.

**Interface:** Data: one TS.Shell per TV (depth, water, back, ends, ruffle, flow, substrate, lamps, loss, veil, mist). World: TS.fit, TS.place, TS.room_for_animals, TS.bed, TS.Ripple. Unreal: aq_tank_shell.shell(rec, tv, st) and squash(g, rec, moved) in the view's own materials. Films: the tracer takes the view's solids and gives back picture, depth and kind. Code from a scene: its own things inside the box.

**Risk and check:** The mirror and haze sheets have compiled but never been drawn, so five views would share one fault. Check: one Unreal still and GPU ms of the shell alone before any view depends on it. A film could also lose a view's agreed framing: compare each view's shares of the picture (floor, back, ends, surface) before and after.

For: cichlid, goldfish, planted, home-reef, terrarium. Home proposed: aquarium/service/world/tank_shell.py, aquarium/unreal/Python/aq_tank_shell.py, aquarium/tools/tank_shell_motion.py

## The open sea's surface, sunlight, caustics and sun shafts
**make one**, medium. The reef's version is by far the best and already moves with cvars and the breeze. Kelp and penguins need the same thing at other depths. The big tank's is a different light (lamps indoors, tuned live) and stays apart.

Written in:
- reef, `aquarium/unreal/Plugins/SMAquarium/Source/SMAquarium/Private/SMSea.cpp:43-55; aquarium/unreal/Python/aq_sea.py; aquarium/unreal/Shaders/surface.hlsl, sun_light.hlsl, water_volume.hlsl`: A real wave field in the plug-in drives surface, caustics and beams together. Caustic maps for three depths (1.2, 2.0, 3.3 m). Reef patch colours are written into the mirror.
- big-tank, `aquarium/unreal/Shaders/bigtank.hlsl:42-44 (caustic), bigtank_surface.hlsl, bigtank_lamp.hlsl, bigtank_shafts.hlsl`: An indoor pool under lamps: soft sum of waves, pools of light, shafts as additive curtains, a dark mirror seen at a low angle.
- kelp, `aquarium/tools/kelp_motion.py:762 (background); aquarium/tools/kelp_look.py:76, :113 (sweep, light_field)`: Film only: a sine glow where a sight line reaches the surface. 6.6 m of water, twice the deepest caustic map.
- penguins, `aquarium/tools/penguins_sketch.py:237-262`: Sketch only: one-bounce mirror of the pool with sine streaks of sky; a net pattern painted on the floor.

**Start from:** aquarium/unreal/Python/aq_materials.py:water and sun_light with aq_sea.py. Turn the mirror's reef colours into parameters, and the caustic depths and water depth into plug-in settings.

**Interface:** Data: sea {wind, fetch, chop, swell, wander} as the existing sm.Sea.* values, sun {direction, colour, intensity}, caustic_depths [3], mirror [near, far colour], rays {from, gain}. Code from a scene: none.

**Risk and check:** The plug-in is shared with the live reef, so a wrong default changes the reef or slows it. Check: same-seed reef stills and sm.Sea GPU ms before and after, then a still of kelp's bed at 6.6 m to see whether lines stay sharp. Do it after the water-numbers part.

For: reef, kelp, penguins. Home proposed: aquarium/unreal/Python/aq_sea.py and the plug-in's SMSea.cpp

## Drifting specks drawn on the GPU
**make one**, small. Reef and big-tank are the same method written twice; kelp, deep-sea, home-reef and penguins need the same next. The jellies' stay apart: they are moved by animals and are part of the picture.

Written in:
- reef, `aquarium/unreal/Shaders/snow_move.hlsl, snow_light.hlsl; aquarium/unreal/Python/aq_materials.py:215`: A 4 x 4 x 5 m box wrapped round, riding tide and swell; lit by the sun's caustics. The drift's wrap of 400 cm is fixed in SMParams.cpp:336.
- big-tank, `aquarium/unreal/Shaders/bigtank_motes_move.hlsl, bigtank_motes.hlsl; aquarium/unreal/Python/aq_bigtank.py:465 (motes)`: The same hash and wrap with its own box and steady drift, no swell. Fades at the box's faces, blurs near the glass, uneven density, lit by the lamp pools.
- jellies, `aquarium/service/world/jellies.py:913 (specks_step); aquarium/unreal/Python/aq_jellies.py:218`: Each speck's place comes from the world, because the bells' rings push it.
- deep-sea, `aquarium/tools/deep_sea_motion.py:905 (Specks)`: Film only: fine points, soft flakes and a few big flocs in three sizes, sinking 1 mm/s, lit by the narrow lamps.
- kelp, `aquarium/tools/kelp_motion.py:358 (drift)`: Film only: 320 grains riding the plant's water.

**Start from:** aquarium/unreal/Shaders/bigtank_motes_move.hlsl (box as a number, fades, blur near glass). Take riding Surge0/Surge1 from snow_move.hlsl and the size classes from deep_sea_motion.Specks.

**Interface:** Data: specks {box, at, count, size, sink, swirl, flakes, light}. It rides the scene's tide and swell through the existing collection vectors. Code from a scene: at most the name of its light rule (sun, lamps, own).

**Risk and check:** Specks may jump when the box is not 400 cm, because the plug-in wraps the drift at 400: use a box that is a multiple of 400 or send the box. Check: a 60 s clip across several wraps. Reef and big-tank move only if a still and a clip look the same.

For: kelp, deep-sea, penguins, home-reef, big-tank and reef (later). Home proposed: aquarium/unreal/Python/aq_materials.py (one master, one instance per scene), beside the present M_Snow

## The day's clock: which light values follow the hour, and one night level
**make one**, small. Day is nearly general: only its table of values and two reef constants are fixed. Five tank views need lamps on a timer, and kelp and home-reef already take a night level.

Written in:
- reef, `aquarium/service/daylight.py:30 (PATHS), :39 (Day), :24-26 (LOWEST, DEPTH_M)`: Keys by hour, a slider, real sun times. The list of engine values is fixed to the reef's sun, sky, exposure, caustics and rays; depth 3.1 m is the reef's.
- jellies, `aquarium/service/glow.py:56 (Glow)`: Same shape of class but no sun: slow drift of the black light's colour and a daytime boost. Uses daylight.sun_outside. I found nothing in the service that creates it.
- tank shell, `aquarium/unreal/Python/aq_tank_shell.py:162 (lamp), value mpc:TankShell.Lamp`: One 0 to 1 level for all lamps, waiting for something to drive it.

**Start from:** aquarium/service/daylight.py:Day. Move PATHS and the depth into the scene's day data; split the reef animals' night hours out of day.yaml.

**Interface:** Day(spec): spec.keys = {hour: {name: value}}, spec.paths = {name: engine path}, optional sun {lowest, depth}. day.night() -> 0..1, given to the world's set_night. Code from a scene: none.

**Risk and check:** The reef's evening could change. Check: the values Day sends at each half hour are identical before and after for the present day.yaml. Glow stays its own; deep-sea has no day.

For: reef, kelp, penguins, cichlid, goldfish, planted, home-reef, terrarium. Home proposed: aquarium/service/daylight.py

## Unreal plumbing: numbers pasted into shader text, a material graph's vertex data, fog and post settings, and taking a still
**make one**, small. Four copies of the same plumbing, and eight scenes about to write a fifth to twelfth. It changes no picture.

Written in:
- reef, `aquarium/unreal/Python/aq_materials.py:32, :36, :68 (Aq); aquarium/unreal/Python/aq_level.py:86 (water), :116 (post)`: The first of each. Post: manual exposure, bloom .25, Lumen.
- big-tank, `aquarium/unreal/Python/aq_bigtank.py:184, :188, :201 (Tank), :776 (still); grade at about :584-599; fog at about :684`: Same helpers rewritten; bloom .45; own fog set-up.
- jellies, `aquarium/unreal/Python/aq_jellies.py:146, :154 (Jelly), :260 (post), :343 (still)`: Same helpers rewritten; its post turns the tone curve off and uses its own grade.
- tank shell, `aquarium/unreal/Python/aq_tank_shell.py:58, :62, :77 (Shell), :319 (still)`: Same helpers rewritten; one instance per tank.

**Start from:** aquarium/unreal/Python/aq_materials.py:Aq for the graph methods; aq_bigtank.py:still for the still, as it has frames, quality and cost.

**Interface:** Graph.raw(name, body, width), place(), own(i), code(shaders, numbers); aq_level.post(st, **changes); aq_level.fog(st, loss, albedo, height); aq_level.still(out, level, camera, size, warmup, frames, quality). A scene gives numbers and its own shaders.

**Risk and check:** A live scene's materials rebuilt with changed text. Do not move live scenes for its own sake; when one moves, the generated shader text must be byte for byte the same.

For: all scenes being built, the four that exist, as their owners next edit them. Home proposed: aquarium/unreal/Python/aq_lib.py (Graph) and aq_level.py (post, fog, still)

## Lamps shining through hazy water: narrow beams and a glow round them
**leave apart**, medium. Four different lights. Deep-sea is the only scene lit by aimed lamps inside the water, and that is its whole picture; adding it to the shell would mean several switches in the sheet five tanks use. If deep-sea draws its beams with a sheet, it should copy the shell's method as a separate shader.

Written in:
- tank shell, `aquarium/unreal/Shaders/tank_shell.hlsl (passing) with the haze sheet; aquarium/tools/tank_shell_motion.py:185 (passing), :251 (_haze)`: Up to four lamps above the water, cone and distance, summed in a few steps on a sheet behind the glass. Not shadowed.
- deep-sea, `aquarium/tools/deep_sea_sketch.py (phase, lamplight, window)`: Four lamps placed anywhere and aimed; light scatters mostly forwards, so a beam towards the viewer is bright; loss on the way out and back; 30 steps. Film only.
- big-tank, `aquarium/unreal/Shaders/bigtank_shafts.hlsl`: Additive curtains under fixed lamps, with a slow moving net. Tuned by eye.
- reef, `aquarium/unreal/Shaders/sun_light.hlsl with volumetric fog`: Sun through waves; the engine's fog does the beams.

**Start from:** For deep-sea: deep_sea_sketch.py:lamplight and phase as the rule, on tank_shell's haze sheet as the method, or the engine's fog with spot lights if a still shows that is enough.

**Interface:** None shared. The lamp record (place, aim, half angle, colour, power) should have the same field names as TS.Lamp.

**Risk and check:** Nothing moves over. For deep-sea: GPU ms of four lamps, and banding in dark water; check with a dark still at full size.

For: deep-sea. Home proposed: deep-sea's own Unreal module

## Water in the grey films: loss and haze by distance, and the finish of the picture
**already one**, small. scene_film has it. What is missing is that the numbers live in the scene file, so the film the owner approves and the Unreal picture use the same water.

Written in:
- all film tools, `aquarium/tools/scene_film.py:47 (Water), :163 (finish)`: The shared one: loss, veil and curve as numbers.
- cichlid, goldfish, home-reef, `cichlid_sketch.py:~190 (veil .55), goldfish_sketch.py:41 (FOG), home_reef_sketch.py (FOG)`: One exponential each, own constants, own sum.
- planted, penguins, terrarium, deep-sea, `planted_sketch.py:44-49 (loss, veil per tank), penguins_sketch.py:76-77, terrarium_sketch.py:36 (MURK), deep_sea_sketch.py:41-44`: Same rule, numbers typed in the tool and not read by Unreal later.

**Start from:** aquarium/tools/scene_film.py:Water, filled from the scene's `water` block (open water) or its TS.Shell (tanks).

**Interface:** Water.of(scene) -> loss, veil, curve. No code from a scene.

**Risk and check:** Films already shown to the owner change shade when kelp's two sets of numbers become one. Check: the same frame beside the old one; choose the set he has seen.

For: kelp, penguins, deep-sea, and the five tanks through the shell's tracer. Home proposed: aquarium/tools/scene_film.py

## Looks general and is not
- jellies: vortex rings shed by the bells (aquarium/service/world/jellies.py:165 ring_flow, :190 add_ring, :224 rings_step). It looks like a general 'eddies made by animals', but the sums are for a round pulsing bell, and no other scene has asked for wakes that push specks.
- jellies: the loop and gathering current (aquarium/service/world/jellies.py:118). It is shaped to keep these animals in these two windows with no water piling up. A list of waves and eddies cannot stand in for it.
- jellies: self-glow, black light, own post and grade (aquarium/unreal/Shaders/jellies_light.hlsl, aquarium/unreal/Python/aq_jellies.py:260, aquarium/service/glow.py:56). The tone curve is off on purpose.
- home-reef: slack water in and behind an anemone's crown (aquarium/service/world/home_reef_core.py:63 _slowed, :93 _shelter). It depends on that scene's tentacle grid; it should wrap the shared flow, not enter it.
- big-tank: lamp pools, shafts, ruffled surface and back wall (aquarium/unreal/Shaders/bigtank_lamp.hlsl, bigtank_shafts.hlsl, bigtank_surface.hlsl, bigtank_wall). One building's light, tuned live.
- big-tank: the classes named Water (aquarium/tools/bigtank_shark_swim.py, bigtank_grouper_swim.py:393, bigtank_manta_swim.py:957, bigtank_turtle_swim.py:~894) are not water. Each holds one kind's bodies and steps swim.py; the shared question there is walls and pushing apart, which belongs to the bodies' system.
- penguins: the acrylic dome and bore (aquarium/tools/penguins_sketch.py:160 bend, :167 dome). Curved glass bends every ray differently; the flat-pane squash is wrong for it.
- deep-sea: thick pane with a lit rim, and the lure's glow (aquarium/tools/deep_sea_sketch.py dress, deep_sea_motion.py LURE_GLOW).
- kelp: light through the blades by a light grid (aquarium/tools/kelp_look.py:76 sweep, :113 light_field). A film tool's answer for leaves; Unreal's own shadows and leaf shading do that job.
- kelp: pushing a fish by the water's acceleration (aquarium/service/world/kelp_body.py:306 _push). Real physics that swim.step (swim.py:315) lacks. Only a scene with strong swell needs it: an optional `accel` argument at most.
- reef: the boat's wake (aquarium/handover/wip/boat/unreal). It writes into the reef's sea surface; nothing else has boats.
- reef: animals' beds and bedtimes (aquarium/service/world/night.py). Looks like day and night, but is which animal goes where.

## Order
- 1. Water numbers as live parameters instead of the compiled LOOK, with one `water` block per scene file. It lets kelp, penguins and home-reef use the reef's fish, sand, rock and surface materials instead of each writing a set.
- 2. The tank shell in the five tank views: draw it once in Unreal, then cichlid, goldfish, planted, home-reef and terrarium drop their own glass, haze, mirrors and lamps. No new module is needed.
- 3. One moving water in aquarium/service/world/water.py for kelp, home-reef and deep-sea. It also puts right the phase kelp sends to Unreal (kelp.py:762).
- 4. The Unreal plumbing in aq_lib.py and aq_level.py (graph helpers, fog, post, still). Small, and best done before eight scenes copy it again. New scenes only; live ones are not touched.
- 5. The reef's sea surface, sun and caustics at other depths and colours, for kelp and penguins. After 1.
- 6. The shared speck material, for kelp, deep-sea, penguins and home-reef.
- 7. Day with a scene's own list of values, for the tank lamps and kelp.
- 8. Films reading the scene's water block through scene_film.Water.

## Not settled
- How completely I read: the world modules, the main shaders and the sketches' picture functions were read whole. Only partly read: tank_shell_motion.py's tracer, kelp_look.py after about line 205, the anemone, moray, treeworm and watchman shaders, runner.py and __main__.py, and the boat's wake sources. Line numbers marked ~ or 'about' come from an earlier read of files that are being edited.
- Whether reading the water from the parameter collection costs measurable GPU time against literals. It needs one timed run on the reef.
- Whether any reef animal's material already uses two parameter collections, which I believe is the engine's limit.
- Whether the tank shell's mirrors and haze look right and fit the frame time. Its own note says nothing of it has been drawn in Unreal.
- Whether kelp and penguins will use the plug-in's sea at all. Neither has Unreal code yet. Kelp's 6.6 m of water is beyond the deepest caustic map (3.3 m), and an indoor penguin pool may be nearer the big tank's light than the sea's.
- Whether deep-sea's beams can be the engine's fog with spot lights, or need their own sheet.
- Whether the analytic slope and caustic in aq.hlsl:8-27 are still used. The reef shaders I read take both from the plug-in's maps, and a search found no other caller, so they look dead.
- How jellies runs live. It has no record in aquarium/exhibits (only reef and big-tank), and I found nothing that creates Glow. Its owner should say before its clock is touched.
- Which of kelp's two waters is right: the film tool's loss or the scene file's 12 m sight.
- Whether the breeze should reach other outdoor scenes. It sends the sea's wind to the engine whatever the scene, but its swell reaches only a world whose water has `.swell`, which today is the reef.
- Bubbles: only goldfish_sketch has them, as still grey balls. Nobody has written moving ones, though filters, penguins and the home reef may all want them. If so, write them once, with the specks.
